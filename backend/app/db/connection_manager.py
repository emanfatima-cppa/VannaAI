import threading
import pyodbc
from app.core.config import get_settings

# Explicitly enable ODBC driver-level connection pooling for SQL Server / Azure SQL
pyodbc.pooling = True

settings = get_settings()

# ── Instance → raw ODBC or SQLAlchemy connection string ─────────────────────
INSTANCE_CONN_STRINGS: dict[str, str] = {
    "hr_policies":       settings.db_connection_string,
    "hr_salaries":       settings.db_connection_string,
    "it_meetingsphere":  settings.db_connection_string,
    "it_cdxp":            settings.azure_sql_connection_string,
    "it_rms":            settings.rms_connection_string,
    "it_pop":            settings.pop_connection_string,
}

# ── Instance → human readable metadata ───────────────────────────────────────
INSTANCE_META: dict[str, dict] = {
    "hr_policies": {
        "label": "HR – Policies",
        "group": "hr_docs",
        "db_type": "sqlserver",
        "description": "Company policy documents and HR guidelines",
    },
    "hr_salaries": {
        "label": "HR – Salaries",
        "group": "hr_docs",
        "db_type": "sqlserver",
        "description": "Salary bands, compensation data",
    },
    "it_meetingsphere": {
        "label": "Meeting Sphere Project",
        "group": "IT_docs",
        "db_type": "sqlserver",
        "description": "Meeting Sphere project database",
    },
    "it_cdxp": {
        "label": "CDXP Project",
        "group": "IT_docs",
        "db_type": "azure_sql",
        "description": "Resource Management System on Azure SQL",
    },
    "it_rms": {
        "label": "RMS (ECM Offline)",
        "group": "IT_docs",
        "db_type": "sqlserver",
        "description": "RMS record management database (ecmoffline_dev)",
    },
    "it_pop": {
        "label": "POP Analytics",
        "group": "IT_docs",
        "db_type": "oracle",
        "description": "Purchase of Power Analytics (Verified/Unverified Invoices, IPP Vendors, Block & Fuel-wise data)",
    },
}

_oracle_pools: dict[str, any] = {}
_oracle_pool_lock = threading.Lock()


def get_oracle_pool(instance_key: str):
    """Return (and cache) an oracledb Session Pool for this instance."""
    if instance_key not in _oracle_pools:
        with _oracle_pool_lock:
            if instance_key not in _oracle_pools:
                import oracledb
                from sqlalchemy.engine import make_url

                conn_str = INSTANCE_CONN_STRINGS.get(instance_key)
                if not conn_str:
                    raise ValueError(f"No connection string for instance: {instance_key}")

                url = make_url(conn_str)
                username = url.username
                password = url.password
                host = url.host
                port = url.port or 1521

                service_name = url.query.get("service_name")
                sid = url.query.get("sid") or (url.database if url.database else None)

                if service_name:
                    dsn = oracledb.makedsn(host, port, service_name=service_name)
                elif sid:
                    dsn = oracledb.makedsn(host, port, sid=sid)
                else:
                    dsn = f"{host}:{port}"

                _oracle_pools[instance_key] = oracledb.create_pool(
                    user=username,
                    password=password,
                    dsn=dsn,
                    min=2,
                    max=10,
                    increment=1,
                    getmode=oracledb.POOL_GETMODE_WAIT,
                    expire_time=2,            # Send TCP keep-alive every 2 mins to prevent firewall drop
                    tcp_connect_timeout=10,   # Fail fast in 10s if network is unreachable
                )
    return _oracle_pools[instance_key]


def get_connection(instance_key: str):
    """
    Return a DB connection.
    For SQL Server / Azure SQL: returns pyodbc.Connection.
    For Oracle: acquires connection from the session pool.
    """
    conn_str = INSTANCE_CONN_STRINGS.get(instance_key)
    if not conn_str:
        raise ValueError(f"No connection string for instance: {instance_key}")

    meta = INSTANCE_META.get(instance_key, {})
    db_type = meta.get("db_type", "sqlserver")

    if db_type == "oracle":
        pool = get_oracle_pool(instance_key)
        return pool.acquire()
    else:
        return pyodbc.connect(conn_str, timeout=30)


def get_all_instances() -> list[dict]:
    return [
        {"key": k, **v}
        for k, v in INSTANCE_META.items()
    ]