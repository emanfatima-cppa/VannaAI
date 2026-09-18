// src/components/chat/ResultsTable.jsx
import { useState, useRef, useEffect } from 'react'
import { ChevronLeft, ChevronRight, Table as TableIcon } from 'lucide-react'

export default function ResultsTable({ results }) {
  const tableWrapRef = useRef(null)
  const [canScrollLeft, setCanScrollLeft] = useState(false)
  const [canScrollRight, setCanScrollRight] = useState(false)

  if (!results || results.length === 0) {
    return <p style={styles.empty}>No rows returned.</p>
  }

  const columns = Object.keys(results[0])

  const checkScroll = () => {
    if (!tableWrapRef.current) return
    const { scrollLeft, scrollWidth, clientWidth } = tableWrapRef.current
    setCanScrollLeft(scrollLeft > 5)
    setCanScrollRight(scrollLeft < scrollWidth - clientWidth - 5)
  }

  useEffect(() => {
    checkScroll()
    const container = tableWrapRef.current
    if (container) {
      container.addEventListener('scroll', checkScroll)
      window.addEventListener('resize', checkScroll)
    }
    return () => {
      if (container) {
        container.removeEventListener('scroll', checkScroll)
      }
      window.removeEventListener('resize', checkScroll)
    }
  }, [results])

  const handleScrollLeft = () => {
    if (tableWrapRef.current) {
      tableWrapRef.current.scrollBy({ left: -320, behavior: 'smooth' })
    }
  }

  const handleScrollRight = () => {
    if (tableWrapRef.current) {
      tableWrapRef.current.scrollBy({ left: 320, behavior: 'smooth' })
    }
  }

  return (
    <div style={styles.wrapper}>
      {/* Bright Meta Header Badge (Rows & Columns) */}
      <div style={styles.metaRow}>
        <div style={styles.metaBadge}>
          <TableIcon size={13} style={{ marginRight: 6, opacity: 0.9 }} />
          <span>
            {results.length} row{results.length !== 1 ? 's' : ''} &bull; {columns.length} column{columns.length !== 1 ? 's' : ''}
          </span>
        </div>
        {(canScrollLeft || canScrollRight) && (
          <div style={styles.scrollHint}>
            Use arrows to scroll table horizontally
          </div>
        )}
      </div>

      {/* Table Container with Sticky Header & Scroll Navigation */}
      <div style={styles.containerRel}>
        {/* Left Scroll Button */}
        {canScrollLeft && (
          <button
            onClick={handleScrollLeft}
            style={{ ...styles.scrollBtn, left: 6 }}
            title="Scroll Left"
          >
            <ChevronLeft size={16} />
          </button>
        )}

        {/* Right Scroll Button */}
        {canScrollRight && (
          <button
            onClick={handleScrollRight}
            style={{ ...styles.scrollBtn, right: 6 }}
            title="Scroll Right"
          >
            <ChevronRight size={16} />
          </button>
        )}

        {/* Table Wrapper (Sticky Header + Scrollable Area) */}
        <div ref={tableWrapRef} style={styles.tableWrap}>
          <table style={styles.table}>
            <thead>
              <tr>
                {columns.map((col) => (
                  <th key={col} style={styles.th}>{col}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {results.map((row, i) => (
                <tr key={i} style={i % 2 === 1 ? styles.trAlt : {}}>
                  {columns.map((col) => (
                    <td key={col} style={styles.td}>
                      {row[col] === null ? <span style={styles.null}>NULL</span> : String(row[col])}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}

const styles = {
  wrapper: { marginTop: 12 },
  metaRow: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: 8,
  },
  metaBadge: {
    display: 'inline-flex',
    alignItems: 'center',
    background: 'rgba(170, 59, 255, 0.1)',
    border: '1px solid rgba(170, 59, 255, 0.25)',
    color: 'var(--accent, #aa3bff)',
    padding: '4px 12px',
    borderRadius: 14,
    fontSize: 11.5,
    fontWeight: 600,
    letterSpacing: 0.2,
    boxShadow: '0 2px 6px rgba(170, 59, 255, 0.08)',
  },
  scrollHint: {
    fontSize: 11,
    color: 'var(--text-muted, #94a3b8)',
    fontStyle: 'italic',
  },
  containerRel: {
    position: 'relative',
    borderRadius: 'var(--radius)',
    border: '1px solid var(--border)',
    overflow: 'hidden',
  },
  tableWrap: {
    overflowX: 'auto',
    overflowY: 'auto',
    maxHeight: '440px',
    scrollbarWidth: 'thin',
    position: 'relative',
  },
  table: { width: '100%', borderCollapse: 'collapse', fontSize: 12 },
  th: {
    position: 'sticky',
    top: 0,
    zIndex: 10,
    padding: '8px 12px',
    textAlign: 'left',
    background: 'var(--bg-3)',
    color: 'var(--text-secondary)',
    fontWeight: 600,
    fontSize: 11,
    textTransform: 'uppercase',
    letterSpacing: 0.5,
    whiteSpace: 'nowrap',
    borderBottom: '1px solid var(--border)',
  },
  td: {
    padding: '7px 12px',
    color: 'var(--text-primary)',
    borderBottom: '1px solid var(--border)',
    whiteSpace: 'nowrap',
  },
  trAlt: { background: 'rgba(255,255,255,0.02)' },
  scrollBtn: {
    position: 'absolute',
    top: '50%',
    transform: 'translateY(-50%)',
    zIndex: 20,
    width: 30,
    height: 30,
    borderRadius: '50%',
    background: 'var(--bg-2)',
    border: '1px solid var(--border)',
    color: 'var(--text-secondary)',
    boxShadow: '0 2px 8px rgba(0,0,0,0.15)',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    cursor: 'pointer',
    outline: 'none',
    transition: 'all 0.15s ease',
  },
  null: { color: 'var(--text-muted)', fontStyle: 'italic' },
  empty: { color: 'var(--text-muted)', fontSize: 13, marginTop: 8 },
}