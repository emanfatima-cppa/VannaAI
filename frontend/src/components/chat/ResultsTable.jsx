// src/components/chat/ResultsTable.jsx
import { useState, useRef, useEffect } from 'react'
import { ChevronLeft, ChevronRight, Table as TableIcon, ArrowUpDown, ArrowUp, ArrowDown } from 'lucide-react'

// Convert 24h time string (HH:MM or HH:MM:SS) to 12h AM/PM format (e.g. 14:30:25 → 2:30:25 PM)
const to12h = (timeStr) => {
  const parts = timeStr.split(':')
  const h = parseInt(parts[0], 10)
  const rest = parts.slice(1).join(':')
  const suffix = h < 12 ? 'AM' : 'PM'
  const h12 = h % 12 || 12
  return `${h12}:${rest} ${suffix}`
}

// Helper to clean any date value string to DD-MM-YYYY (or DD-MM-YYYY H:MM:SS AM/PM if timestamp)
const getCleanString = (val) => {
  if (val === null || val === undefined) return ''
  if (typeof val === 'string') {
    const s = val.trim()
    // Already backend-formatted with AM/PM — pass through
    if (/^\d{2}-\d{2}-\d{4}\s+\d{1,2}:\d{2}(?::\d{2})?\s+(AM|PM)$/.test(s)) return s
    // Match YYYY-MM-DD or YYYY/MM/DD (with optional time)
    const mIso = s.match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})(?:[T ](\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?))?$/)
    if (mIso) {
      const yyyy = mIso[1]
      const mm = mIso[2].padStart(2, '0')
      const dd = mIso[3].padStart(2, '0')
      const timeStr = mIso[4] ? mIso[4].split('.')[0] : null
      if (timeStr && timeStr !== '00:00:00' && timeStr !== '00:00') {
        return `${dd}-${mm}-${yyyy} ${to12h(timeStr)}`
      }
      return `${dd}-${mm}-${yyyy}`
    }
    // Match DD/MM/YYYY or DD-MM-YYYY (with optional time)
    const mDmy = s.match(/^(\d{1,2})[-/](\d{1,2})[-/](\d{4})(?:[T ](\d{2}:\d{2}(?::\d{2})?(?:\.\d+)?))?$/)
    if (mDmy) {
      const dd = mDmy[1].padStart(2, '0')
      const mm = mDmy[2].padStart(2, '0')
      const yyyy = mDmy[3]
      const timeStr = mDmy[4] ? mDmy[4].split('.')[0] : null
      if (timeStr && timeStr !== '00:00:00' && timeStr !== '00:00') {
        return `${dd}-${mm}-${yyyy} ${to12h(timeStr)}`
      }
      return `${dd}-${mm}-${yyyy}`
    }
  }
  return String(val)
}

const getSortableTimestamp = (cleanStr) => {
  const mDdMmYyyy = cleanStr.match(/^(\d{2})-(\d{2})-(\d{4})(?:\s+(\d{2}:\d{2}(?::\d{2})?))?$/)
  if (mDdMmYyyy) {
    const [, dd, mm, yyyy, timeStr] = mDdMmYyyy
    const isoTime = timeStr || '00:00:00'
    const t = new Date(`${yyyy}-${mm}-${dd}T${isoTime}`).getTime()
    return isNaN(t) ? null : t
  }
  const dateParsed = Date.parse(cleanStr)
  return isNaN(dateParsed) ? null : dateParsed
}

const formatCellValue = (val, col) => {
  if (val === null || val === undefined) return <span style={styles.null}>NULL</span>
  let cleanStr = getCleanString(val)
  if (col && typeof col === 'string') {
    const upperCol = col.toUpperCase()
    if (upperCol.includes('DELAY') || upperCol.includes('DAYS')) {
      cleanStr = cleanStr.replace(/^-/, '')
    }
  }
  return cleanStr
}

const formatColumnHeader = (col) => {
  if (!col) return ''
  const upper = col.toUpperCase()
  if (upper === 'RECIPIENT_ROLE' || upper === 'RECIPIENT_NAME' || upper === 'RECIPIENT ROLE') {
    return 'Employee Name'
  }
  return col
}

export default function ResultsTable({ results }) {
  const tableWrapRef = useRef(null)
  const [canScrollLeft, setCanScrollLeft] = useState(false)
  const [canScrollRight, setCanScrollRight] = useState(false)
  const [sortCol, setSortCol] = useState(null)
  const [sortDir, setSortDir] = useState('asc')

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

  const handleSort = (col) => {
    if (sortCol !== col) {
      setSortCol(col)
      setSortDir('asc')
    } else if (sortDir === 'asc') {
      setSortDir('desc')
    } else {
      setSortCol(null)
      setSortDir('asc')
    }
  }

  const sortedResults = [...results].sort((a, b) => {
    if (!sortCol) return 0
    const valA = a[sortCol]
    const valB = b[sortCol]

    if (valA === null || valA === undefined) return 1
    if (valB === null || valB === undefined) return -1

    const cleanA = getCleanString(valA)
    const cleanB = getCleanString(valB)

    // Check if dates
    const dateA = getSortableTimestamp(cleanA)
    const dateB = getSortableTimestamp(cleanB)
    if (dateA !== null && dateB !== null) {
      return sortDir === 'asc' ? dateA - dateB : dateB - dateA
    }

    // Check if numbers
    const numA = Number(cleanA)
    const numB = Number(cleanB)
    if (!isNaN(numA) && !isNaN(numB) && cleanA.trim() !== '' && cleanB.trim() !== '') {
      return sortDir === 'asc' ? numA - numB : numB - numA
    }

    // String locale comparison
    return sortDir === 'asc'
      ? cleanA.localeCompare(cleanB)
      : cleanB.localeCompare(cleanA)
  })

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
        <div style={styles.scrollHint}>
          Click headers to sort &bull; Use arrows to scroll
        </div>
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
                  <th
                    key={col}
                    style={{
                      ...styles.th,
                      cursor: 'pointer',
                      userSelect: 'none',
                      background: sortCol === col ? 'var(--bg-4, rgba(170, 59, 255, 0.15))' : 'var(--bg-3)',
                    }}
                    onClick={() => handleSort(col)}
                    title={`Click to sort by ${col}`}
                  >
                    <div style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                      <span>{formatColumnHeader(col)}</span>
                      {sortCol === col ? (
                        sortDir === 'asc' ? <ArrowUp size={12} /> : <ArrowDown size={12} />
                      ) : (
                        <ArrowUpDown size={11} style={{ opacity: 0.4 }} />
                      )}
                    </div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {sortedResults.map((row, i) => (
                <tr key={i} style={i % 2 === 1 ? styles.trAlt : {}}>
                  {columns.map((col) => (
                    <td key={col} style={styles.td}>
                      {formatCellValue(row[col], col)}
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