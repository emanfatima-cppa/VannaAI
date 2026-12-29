"""app/core/payload_crypto.py – RSA-OAEP (SHA-256) decryption for login payloads.

Generates a 2048-bit RSA keypair in memory on startup (or loads an optional PEM
from the AUTH_RSA_PRIVATE_KEY env variable if running multiple workers).
Private key never leaves server memory and decrypted passwords are never logged
or stored.
"""
import base64
import hashlib
import logging
import os
from functools import lru_cache
from typing import Dict

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _get_keypair():
    pem_env = os.environ.get("AUTH_RSA_PRIVATE_KEY")
    if pem_env:
        private_key = serialization.load_pem_private_key(
            pem_env.replace("\\n", "\n").encode("utf-8"),
            password=None,
        )
        logger.info("[PayloadCrypto] Loaded RSA private key from AUTH_RSA_PRIVATE_KEY")
    else:
        private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        )
        logger.info("[PayloadCrypto] Generated ephemeral 2048-bit RSA keypair for login payload encryption")

    public_key = private_key.public_key()
    public_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")

    public_numbers = public_key.public_numbers()
    spki_der = public_key.public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    key_id = hashlib.sha256(spki_der).hexdigest()[:16]

    return {
        "private_key": private_key,
        "public_key_pem": public_pem,
        "n_hex": format(public_numbers.n, "x"),
        "e": public_numbers.e,
        "key_bytes": (public_key.key_size + 7) // 8,
        "key_id": key_id,
    }


def get_public_key_info() -> Dict[str, object]:
    """Return public key details safe to expose to the frontend."""
    kp = _get_keypair()
    return {
        "key_id": kp["key_id"],
        "algorithm": "RSA-OAEP-SHA256",
        "public_key_pem": kp["public_key_pem"],
        "n": kp["n_hex"],
        "e": kp["e"],
        "key_bytes": kp["key_bytes"],
    }


def get_current_key_id() -> str:
    return _get_keypair()["key_id"]


def decrypt_password(encrypted_b64: str) -> str:
    """Decrypt a base64-encoded RSA-OAEP (SHA-256 / MGF1-SHA-256) password payload."""
    kp = _get_keypair()
    try:
        ciphertext = base64.b64decode(encrypted_b64, validate=True)
    except Exception as exc:
        raise ValueError("Invalid base64 ciphertext") from exc

    if len(ciphertext) != kp["key_bytes"]:
        raise ValueError("Ciphertext length does not match RSA key size")

    try:
        plaintext_bytes = kp["private_key"].decrypt(
            ciphertext,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None,
            ),
        )
        return plaintext_bytes.decode("utf-8")
    except Exception as exc:
        raise ValueError("Failed to decrypt password payload") from exc
