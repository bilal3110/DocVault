import { useCallback, useEffect, useState } from 'react'
import { ScrollText } from 'lucide-react'
import { adminApi } from '../../api/admin'
import AppShell from '../../components/layout/AppShell'

export default function AuditLogsPage() {
  const [logs, setLogs] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [filters, setFilters] = useState({ action: '', outcome: '', actorUsername: '' })

  const loadLogs = useCallback(async (activeFilters = filters) => {
    setLoading(true)
    setError('')
    try {
      const res = await adminApi.listAuditLogs({
        action: activeFilters.action,
        outcome: activeFilters.outcome,
        actorUsername: activeFilters.actorUsername,
        limit: 100,
      })
      setLogs(res.items || [])
      setTotal(res.total || 0)
    } catch (err) {
      setError(err.message || 'Unable to load audit logs.')
    } finally {
      setLoading(false)
    }
  }, [filters])

  useEffect(() => {
    loadLogs(filters)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const handleFilterSubmit = (event) => {
    event.preventDefault()
    loadLogs(filters)
  }

  return (
    <AppShell title="Audit logs" subtitle="Immutable security and activity trail across DocVault">
      <div className="admin-summary-row">
        <div className="stat-card">
          <span><ScrollText size={21} /></span>
          <div><strong>{total}</strong><p>Recorded audit events</p></div>
        </div>
        <button className="secondary-button" onClick={() => loadLogs(filters)} disabled={loading}>
          {loading ? 'Refreshing…' : 'Refresh logs'}
        </button>
      </div>

      <form className="dashboard-toolbar" onSubmit={handleFilterSubmit}>
        <input
          className="toolbar-input"
          type="text"
          placeholder="Filter by username…"
          value={filters.actorUsername}
          onChange={(e) => setFilters({ ...filters, actorUsername: e.target.value })}
        />
        <input
          className="toolbar-input"
          type="text"
          placeholder="Action (e.g. DOCUMENT_UPLOAD)"
          value={filters.action}
          onChange={(e) => setFilters({ ...filters, action: e.target.value })}
        />
        <select
          className="toolbar-select"
          value={filters.outcome}
          onChange={(e) => setFilters({ ...filters, outcome: e.target.value })}
        >
          <option value="">All outcomes</option>
          <option value="success">Success</option>
          <option value="denied">Denied</option>
          <option value="failure">Failure</option>
        </select>
        <button className="primary-button compact-button" type="submit">Apply</button>
      </form>

      {error && <div className="form-alert dashboard-banner" role="alert">{error}</div>}

      <section className="users-card">
        <div className="table-heading">
          <div>
            <h2>Security events</h2>
            <p>Read-only log records. Ordinary users and administrators cannot alter or delete entries.</p>
          </div>
        </div>
        {loading ? (
          <div className="empty-state">
            <span><ScrollText size={25} /></span>
            <h3>Loading audit logs…</h3>
          </div>
        ) : logs.length === 0 ? (
          <div className="empty-state">
            <span><ScrollText size={25} /></span>
            <h3>No matching audit records</h3>
            <p>Try clearing your filter criteria.</p>
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Timestamp</th>
                  <th>Actor</th>
                  <th>Action</th>
                  <th>Outcome</th>
                  <th>Target</th>
                  <th>Detail</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((entry) => (
                  <tr key={entry.id}>
                    <td>{new Intl.DateTimeFormat('en', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(entry.created_at))}</td>
                    <td>{entry.actor_username ? `@${entry.actor_username}` : 'system'}</td>
                    <td><code>{entry.action}</code></td>
                    <td>
                      <span className={entry.outcome === 'success' ? 'status-badge' : 'blocked-badge'}>
                        {entry.outcome}
                      </span>
                    </td>
                    <td>{entry.target_type || '-'}</td>
                    <td>{entry.detail || '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </AppShell>
  )
}
