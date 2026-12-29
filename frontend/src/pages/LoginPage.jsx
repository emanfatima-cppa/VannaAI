// src/pages/LoginPage.jsx
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Eye, EyeOff } from 'lucide-react'
import { loginWindows } from '../services/api'
import useStore from '../store/useStore'
import toast from 'react-hot-toast'

export default function LoginPage() {
  const setAuth = useStore((s) => s.setAuth)
  const navigate = useNavigate()

  const WIN_DOMAIN = 'CPPA'
  const [winUsername, setWinUsername] = useState('')
  const [winPassword, setWinPassword] = useState('')
  const [showWinPassword, setShowWinPassword] = useState(false)
  const [winLoading, setWinLoading] = useState(false)

  const handleWindowsSubmit = async (e) => {
    e.preventDefault()
    setWinLoading(true)
    try {
      const data = await loginWindows(winUsername, winPassword, WIN_DOMAIN)
      sessionStorage.removeItem('sso_disabled')
      setAuth({ username: data.username, roles: data.roles }, data.access_token)
      toast.success(`Windows login successful! Welcome, ${data.username}`)
      const target = localStorage.getItem('redirectAfterLogin') || '/chat'
      if (target.startsWith('/share/')) {
        const sid = target.split('/share/')[1]
        if (sid) sessionStorage.setItem(`share_authed_${sid}`, 'true')
      }
      localStorage.removeItem('redirectAfterLogin')
      navigate(target)
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Windows Authentication failed')
    } finally {
      setWinLoading(false)
    }
  }

  return (
    <div style={styles.page}>
      <div style={styles.modalCard}>
        <div style={styles.modalHeader}>
          <div style={styles.modalHeaderTitle}>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="#3b82f6">
              <path d="M12 1L3 5v6c0 5.55 3.84 10.74 9 12 5.16-1.26 9-5.45 9-12V5l-9-4zm0 10.99h7c-.53 4.12-3.28 7.79-7 8.94V12H5V6.3l7-3.11v8.8z" />
            </svg>
            Windows Security
          </div>
        </div>
        <div style={styles.modalBody}>
          <div style={styles.modalBranding}>
            <div>
              <h2 style={styles.modalTitle}>Sign in to access this site</h2>
              <p style={styles.modalSubtitle}>Authorization required for CPPA AI Assistant</p>
            </div>
          </div>

          <form onSubmit={handleWindowsSubmit} style={styles.modalForm}>
            <div style={styles.inputGroup}>
              <label style={styles.modalLabel}>User name</label>
              <input
                style={styles.modalInput}
                value={winUsername}
                onChange={(e) => setWinUsername(e.target.value)}
                placeholder="e.g. amna.malik"
                autoComplete="username"
                required
                autoFocus
              />
            </div>

            <div style={styles.inputGroup}>
              <label style={styles.modalLabel}>Password</label>
              <div style={{ position: 'relative' }}>
                <input
                  style={{ ...styles.modalInput, paddingRight: 36 }}
                  type={showWinPassword ? 'text' : 'password'}
                  value={winPassword}
                  onChange={(e) => setWinPassword(e.target.value)}
                  placeholder="••••••••••••"
                  autoComplete="current-password"
                  required
                />
                <button
                  type="button"
                  onClick={() => setShowWinPassword(!showWinPassword)}
                  style={styles.eyeBtn}
                  tabIndex={-1}
                  title={showWinPassword ? 'Hide Password' : 'Show Password'}
                >
                  {showWinPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            <div style={styles.inputGroup}>
              <label style={styles.modalLabel}>Domain</label>
              <input
                style={{ ...styles.modalInput, ...styles.readOnlyInput }}
                value={WIN_DOMAIN}
                readOnly
                tabIndex={-1}
                title="Domain is locked to CPPA"
              />
            </div>

            <div style={styles.modalActions}>
              <button
                type="submit"
                style={{ ...styles.okBtn, opacity: winLoading ? 0.7 : 1 }}
                disabled={winLoading}
              >
                {winLoading ? 'Logging in...' : 'OK'}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  )
}

const styles = {
  page: {
    minHeight: '100vh',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: '#1a1d24',
    backgroundImage:
      'radial-gradient(ellipse at 50% 30%, rgba(59,130,246,0.08) 0%, transparent 65%)',
    padding: 16,
  },
  modalCard: {
    width: '100%',
    maxWidth: 420,
    background: '#202634',
    border: '1px solid #3b82f6',
    borderRadius: 6,
    boxShadow: '0 25px 50px -12px rgba(0,0,0,0.6)',
    overflow: 'hidden',
    fontFamily: '"Segoe UI", system-ui, sans-serif',
  },
  modalHeader: {
    background: '#171c26',
    padding: '10px 16px',
    borderBottom: '1px solid #2e374a',
    display: 'flex',
    alignItems: 'center',
  },
  modalHeaderTitle: {
    fontSize: 13,
    fontWeight: 600,
    color: '#94a3b8',
    display: 'flex',
    alignItems: 'center',
    gap: 8,
  },
  modalBody: { padding: '24px 28px' },
  modalBranding: { display: 'flex', gap: 14, marginBottom: 22, alignItems: 'center' },
  modalTitle: { fontSize: 18, fontWeight: 500, color: '#ffffff', margin: 0 },
  modalSubtitle: { fontSize: 12, color: '#94a3b8', margin: '4px 0 0 0' },
  modalForm: { display: 'flex', flexDirection: 'column', gap: 14 },
  inputGroup: { display: 'flex', flexDirection: 'column', gap: 4 },
  modalLabel: {
    fontSize: 11,
    fontWeight: 600,
    color: '#64748b',
    textTransform: 'uppercase',
    letterSpacing: 0.5,
  },
  modalInput: {
    background: '#0f131a',
    border: '1px solid #334155',
    borderRadius: 4,
    padding: '8px 12px',
    color: '#ffffff',
    fontSize: 13,
    outline: 'none',
    transition: 'border-color 0.2s',
    width: '100%',
    boxSizing: 'border-box',
  },
  readOnlyInput: {
    color: '#94a3b8',
    background: '#161b26',
    borderColor: '#252f42',
    cursor: 'not-allowed',
    userSelect: 'none',
  },
  eyeBtn: {
    position: 'absolute',
    right: 10,
    top: '50%',
    transform: 'translateY(-50%)',
    background: 'transparent',
    border: 'none',
    color: '#94a3b8',
    cursor: 'pointer',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    padding: 2,
    zIndex: 5,
  },
  modalActions: { display: 'flex', justifyContent: 'flex-end', marginTop: 12 },
  okBtn: {
    padding: '7px 24px',
    background: '#2563eb',
    color: '#ffffff',
    border: 'none',
    borderRadius: 4,
    fontWeight: 600,
    fontSize: 12,
    cursor: 'pointer',
    minWidth: 80,
    textAlign: 'center',
    transition: 'background-color 0.2s, opacity 0.2s',
  },
}
