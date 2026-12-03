import { useCallback, useEffect, useState } from 'react'
import {
  Ban,
  CalendarDays,
  FileKey,
  FileText,
  Mail,
  Pencil,
  Plus,
  ShieldCheck,
  Trash2,
  UserRound,
  Users,
} from 'lucide-react'
import { adminApi } from '../../api/admin'
import AppShell from '../../components/layout/AppShell'

const ROLE_OPTIONS = [
  { value: 'student', label: 'Student' },
  { value: 'faculty', label: 'Faculty' },
  { value: 'admin', label: 'Administrator' },
]

export default function UsersPage() {
  const [users, setUsers] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selectedUserId, setSelectedUserId] = useState(null)
  const [selectedUserDocs, setSelectedUserDocs] = useState([])
  const [loadingDocs, setLoadingDocs] = useState(false)
  const [showCreate, setShowCreate] = useState(false)

  const selectedUser = users.find((user) => user.id === selectedUserId) || null

  const loadUsers = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const list = await adminApi.listUsers()
      setUsers(list)
    } catch (err) {
      setError(err.message || 'Unable to load users.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadUsers()
  }, [loadUsers])

  const openManageUser = async (userId) => {
    setSelectedUserId(userId)
    setLoadingDocs(true)
    try {
      const docs = await adminApi.listUserDocuments(userId)
      setSelectedUserDocs(docs)
    } catch {
      setSelectedUserDocs([])
    } finally {
      setLoadingDocs(false)
    }
  }

  const handleCreateUser = async (payload) => {
    const created = await adminApi.createUser(payload)
    setUsers((prev) => [created, ...prev])
    return created
  }

  const handleUpdateUser = async (userId, payload) => {
    const updated = await adminApi.updateUser(userId, payload)
    setUsers((prev) => prev.map((u) => (u.id === userId ? updated : u)))
    return updated
  }

  const handleAssignRole = async (userId, role) => {
    const updated = await adminApi.assignRole(userId, role)
    setUsers((prev) => prev.map((u) => (u.id === userId ? updated : u)))
    return updated
  }

  const handleDeleteUser = async (userId) => {
    await adminApi.deleteUser(userId)
    setUsers((prev) => prev.filter((u) => u.id !== userId))
    setSelectedUserId(null)
    setSelectedUserDocs([])
  }

  const handleDeleteDocument = async (docId) => {
    await adminApi.deleteDocument(docId)
    setSelectedUserDocs((prev) => prev.filter((d) => d.id !== docId))
  }

  const handlePasswordChange = async (docId, password) => {
    const updated = await adminApi.updatePublicDocumentPassword(docId, password)
    setSelectedUserDocs((prev) => prev.map((d) => (d.id === docId ? updated : d)))
    return updated
  }

  const handleAccessChange = async (docId, allowedUserIds) => {
    const updated = await adminApi.updatePublicDocumentAccess(docId, allowedUserIds)
    setSelectedUserDocs((prev) => prev.map((d) => (d.id === docId ? updated : d)))
    return updated
  }

  return (
    <AppShell title="Registered users" subtitle="Manage accounts, roles, upload permissions, and public sharing">
      <div className="admin-summary-row">
        <div className="stat-card">
          <span><Users size={21} /></span>
          <div><strong>{users.length}</strong><p>Managed user accounts</p></div>
        </div>
        <button className="primary-button compact-button" onClick={() => setShowCreate(true)}>
          <Plus size={17} /> Create user
        </button>
      </div>

      {error && <div className="form-alert dashboard-banner" role="alert">{error}</div>}

      <section className="users-card admin-users-section">
        <div className="table-heading">
          <div>
            <h2>All users</h2>
            <p>Accounts registered through sign-up or created by administrators.</p>
          </div>
        </div>

        {loading ? (
          <div className="empty-state">
            <span><UserRound size={25} /></span>
            <h3>Loading users…</h3>
            <p>Fetching accounts from the DocVault API.</p>
          </div>
        ) : users.length === 0 ? (
          <div className="empty-state">
            <span><UserRound size={25} /></span>
            <h3>No users yet</h3>
            <p>Newly registered users will appear here.</p>
          </div>
        ) : (
          <div className="admin-user-grid">
            {users.map((user) => (
              <article
                className="admin-user-card clickable-card"
                key={user.id}
                onClick={() => openManageUser(user.id)}
                tabIndex="0"
                role="button"
                onKeyDown={(event) => (event.key === 'Enter' || event.key === ' ') && openManageUser(user.id)}
              >
                <div className="admin-user-head">
                  <span className="admin-avatar">{user.name.charAt(0).toUpperCase()}</span>
                  <div className="admin-badges">
                    <span className="role-badge">{user.role}</span>
                    <span className={!user.is_active || user.can_upload === false ? 'blocked-badge' : 'status-badge'}>
                      {!user.is_active ? 'Disabled' : user.can_upload === false ? 'Upload blocked' : 'Active'}
                    </span>
                  </div>
                </div>
                <h3>{user.name}</h3>
                <p>@{user.username}</p>
                <div className="admin-user-details">
                  <span><Mail size={15} />{user.email}</span>
                  <span>
                    <CalendarDays size={15} />
                    Joined {new Intl.DateTimeFormat('en', { dateStyle: 'medium' }).format(new Date(user.created_at))}
                  </span>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>

      {showCreate && (
        <CreateUserModal
          onCreate={handleCreateUser}
          onClose={() => setShowCreate(false)}
        />
      )}

      {selectedUser && (
        <ManageUserModal
          user={selectedUser}
          users={users}
          documents={selectedUserDocs}
          loadingDocs={loadingDocs}
          onClose={() => setSelectedUserId(null)}
          onUpdate={handleUpdateUser}
          onAssignRole={handleAssignRole}
          onDelete={handleDeleteUser}
          onDeleteDocument={handleDeleteDocument}
          onPasswordChange={handlePasswordChange}
          onAccessChange={handleAccessChange}
        />
      )}
    </AppShell>
  )
}

function CreateUserModal({ onCreate, onClose }) {
  const [form, setForm] = useState({ name: '', username: '', email: '', password: '', role: 'student' })
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    if (form.password.length < 6) return setError('Password must be at least 6 characters.')
    setSaving(true)
    try {
      await onCreate({
        name: form.name.trim(),
        username: form.username.trim().toLowerCase(),
        email: form.email.trim().toLowerCase(),
        password: form.password,
        role: form.role,
        can_upload: true,
      })
      onClose()
    } catch (err) {
      setError(err.message || 'Unable to create user.')
      setSaving(false)
    }
  }

  return (
    <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <div className="modal-card small-admin-modal" role="dialog" aria-modal="true">
        <div className="modal-heading">
          <div>
            <span className="section-label">Administration</span>
            <h2>Create user</h2>
            <p>Add a user account and assign its initial role.</p>
          </div>
          <button className="modal-close" onClick={onClose} aria-label="Close">×</button>
        </div>

        <form className="auth-form" onSubmit={submit}>
          {error && <div className="form-alert" role="alert">{error}</div>}
          <div className="field-row">
            <label className="form-field">
              <span>Full name</span>
              <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required />
            </label>
            <label className="form-field">
              <span>Username</span>
              <input value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} required />
            </label>
          </div>
          <div className="field-row">
            <label className="form-field">
              <span>Email</span>
              <input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required />
            </label>
            <label className="form-field">
              <span>Role</span>
              <select
                className="form-select"
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value })}
              >
                {ROLE_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>{opt.label}</option>
                ))}
              </select>
            </label>
          </div>
          <label className="form-field">
            <span>Login password</span>
            <input type="password" minLength="6" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required />
          </label>
          <div className="modal-actions">
            <button type="button" className="secondary-button" onClick={onClose}>Cancel</button>
            <button className="primary-button compact-button" type="submit" disabled={saving}>
              {saving ? 'Creating…' : 'Create user'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

function ManageUserModal({
  user,
  users,
  documents,
  loadingDocs,
  onClose,
  onUpdate,
  onAssignRole,
  onDelete,
  onDeleteDocument,
  onPasswordChange,
  onAccessChange,
}) {
  const [form, setForm] = useState({ username: user.username, password: '', role: user.role })
  const [filePasswords, setFilePasswords] = useState({})
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [savingAccount, setSavingAccount] = useState(false)
  const [accessDocumentId, setAccessDocumentId] = useState(null)
  const [accessSelections, setAccessSelections] = useState({})

  useEffect(() => {
    setForm({ username: user.username, password: '', role: user.role })
  }, [user.id, user.username, user.role])

  const saveUser = async (event) => {
    event.preventDefault()
    setError('')
    setNotice('')
    if (form.password && form.password.length < 6) {
      return setError('A new password must be at least 6 characters.')
    }
    setSavingAccount(true)
    try {
      const payload = {}
      if (form.username.trim().toLowerCase() !== user.username) {
        payload.username = form.username.trim().toLowerCase()
      }
      if (form.password) {
        payload.password = form.password
      }
      if (Object.keys(payload).length > 0) {
        await onUpdate(user.id, payload)
      }
      if (form.role !== user.role) {
        await onAssignRole(user.id, form.role)
      }
      setForm((value) => ({ ...value, password: '' }))
      setNotice('Account updated successfully.')
    } catch (err) {
      setError(err.message || 'Unable to update user.')
    } finally {
      setSavingAccount(false)
    }
  }

  const toggleUploadPolicy = async () => {
    setError('')
    setNotice('')
    try {
      await onUpdate(user.id, { can_upload: user.can_upload === false })
    } catch (err) {
      setError(err.message || 'Unable to update upload permission.')
    }
  }

  const toggleActiveStatus = async () => {
    setError('')
    setNotice('')
    try {
      await onUpdate(user.id, { is_active: !user.is_active })
    } catch (err) {
      setError(err.message || 'Unable to update account status.')
    }
  }

  const confirmDelete = async () => {
    if (!window.confirm(`Delete ${user.name} and all documents uploaded by this user?`)) return
    setError('')
    try {
      await onDelete(user.id)
    } catch (err) {
      setError(err.message || 'Unable to delete user.')
    }
  }

  const openAccessManager = (doc) => {
    setAccessSelections((current) => ({ ...current, [doc.id]: doc.allowed_user_ids || [] }))
    setAccessDocumentId((current) => (current === doc.id ? null : doc.id))
  }

  const toggleFileAccess = (docId, userId) => setAccessSelections((current) => {
    const selected = current[docId] || []
    return {
      ...current,
      [docId]: selected.includes(userId)
        ? selected.filter((id) => id !== userId)
        : [...selected, userId],
    }
  })

  const saveFileAccess = async (docId) => {
    setError('')
    setNotice('')
    try {
      await onAccessChange(docId, accessSelections[docId] || [])
      setAccessDocumentId(null)
      setNotice('Updated direct sharing access.')
    } catch (err) {
      setError(err.message || 'Unable to update access.')
    }
  }

  const changeDocPassword = async (docId) => {
    setError('')
    setNotice('')
    try {
      await onPasswordChange(docId, filePasswords[docId] || '')
      setFilePasswords({ ...filePasswords, [docId]: '' })
      setNotice('Updated document password.')
    } catch (err) {
      setError(err.message || 'Unable to update document password.')
    }
  }

  const deleteDoc = async (doc) => {
    if (!window.confirm(`Delete ${doc.name}?`)) return
    setError('')
    try {
      await onDeleteDocument(doc.id)
      setNotice(`Deleted ${doc.name}.`)
    } catch (err) {
      setError(err.message || 'Unable to delete document.')
    }
  }

  const accessUsers = users.filter((candidate) => candidate.id !== user.id && candidate.is_active)

  return (
    <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <div className="modal-card manage-user-modal" role="dialog" aria-modal="true">
        <div className="modal-heading">
          <div>
            <span className="section-label">User settings</span>
            <h2>{user.name}</h2>
            <p>Manage account role, access controls, and uploaded documents.</p>
          </div>
          <button className="modal-close" onClick={onClose} aria-label="Close">×</button>
        </div>

        <div className="manage-user-profile">
          <span className="admin-avatar">{user.name.charAt(0).toUpperCase()}</span>
          <div><strong>{user.name}</strong><span>{user.email} · role: {user.role}</span></div>
          <span className={!user.is_active || user.can_upload === false ? 'blocked-badge' : 'status-badge'}>
            {!user.is_active ? 'Disabled' : user.can_upload === false ? 'Upload blocked' : 'Active'}
          </span>
        </div>

        <form className="user-settings-form admin-edit-grid" onSubmit={saveUser}>
          {error && <div className="form-alert full-row" role="alert">{error}</div>}
          {notice && <div className="form-success full-row" role="status">{notice}</div>}
          <label className="form-field">
            <span>Username</span>
            <input value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} required />
          </label>
          <label className="form-field">
            <span>New login password</span>
            <input
              type="password"
              value={form.password}
              onChange={(e) => setForm({ ...form, password: e.target.value })}
              placeholder="Leave blank to keep current"
            />
          </label>
          <label className="form-field">
            <span>Role</span>
            <select
              className="form-select"
              value={form.role}
              onChange={(e) => setForm({ ...form, role: e.target.value })}
            >
              {ROLE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>{opt.label}</option>
              ))}
            </select>
          </label>
          <button className="secondary-button" type="submit" disabled={savingAccount}>
            <Pencil size={15} /> {savingAccount ? 'Saving…' : 'Save account'}
          </button>
        </form>

        <div className="admin-control-row">
          <button
            className={user.can_upload === false ? 'restore-button' : 'warning-button'}
            onClick={toggleUploadPolicy}
          >
            {user.can_upload === false ? <ShieldCheck size={16} /> : <Ban size={16} />}
            {user.can_upload === false ? 'Allow uploads' : 'Block uploads'}
          </button>
          <button
            className={user.is_active ? 'warning-button' : 'restore-button'}
            onClick={toggleActiveStatus}
          >
            {user.is_active ? 'Disable account' : 'Enable account'}
          </button>
          <button className="danger-button" onClick={confirmDelete}>
            <Trash2 size={16} /> Delete user
          </button>
        </div>

        <div className="managed-files">
          <div className="managed-files-title">
            <span><FileText size={17} /> Uploaded documents</span>
            <small>{documents.length} file{documents.length === 1 ? '' : 's'}</small>
          </div>
          {loadingDocs ? (
            <p className="no-managed-files">Loading user documents…</p>
          ) : documents.length === 0 ? (
            <p className="no-managed-files">This user has not uploaded any documents.</p>
          ) : (
            documents.map((doc) => (
              <div className="managed-file-item" key={doc.id}>
                <div className="managed-file-row">
                  <span className="file-icon"><FileText size={18} /></span>
                  <div className="managed-file-info">
                    <strong>{doc.name}</strong>
                    <small>{doc.visibility} · {(doc.allowed_user_ids || []).length} direct access</small>
                  </div>
                  {doc.visibility === 'public' && (
                    <>
                      <button
                        className={`manage-access-button ${accessDocumentId === doc.id ? 'active' : ''}`}
                        onClick={() => openAccessManager(doc)}
                      >
                        <Users size={15} /> Access
                      </button>
                      <div className="file-password-control">
                        <input
                          type="password"
                          placeholder="New file password"
                          value={filePasswords[doc.id] || ''}
                          onChange={(e) => setFilePasswords({ ...filePasswords, [doc.id]: e.target.value })}
                        />
                        <button
                          disabled={(filePasswords[doc.id] || '').length < 4}
                          onClick={() => changeDocPassword(doc.id)}
                          title="Change document password"
                        >
                          <FileKey size={15} />
                        </button>
                      </div>
                    </>
                  )}
                  <button className="delete-file-button" onClick={() => deleteDoc(doc)} aria-label={`Delete ${doc.name}`}>
                    <Trash2 size={15} />
                  </button>
                </div>

                {doc.visibility === 'public' && accessDocumentId === doc.id && (
                  <div className="admin-file-access">
                    <div className="admin-file-access-heading">
                      <div>
                        <strong>Password-free access</strong>
                        <span>Select users who can open this file without its password.</span>
                      </div>
                      <small>{(accessSelections[doc.id] || []).length} selected</small>
                    </div>
                    {accessUsers.length === 0 ? (
                      <div className="no-users-note">No other users are available.</div>
                    ) : (
                      <div className="admin-access-grid">
                        {accessUsers.map((candidate) => (
                          <label key={candidate.id}>
                            <input
                              type="checkbox"
                              checked={(accessSelections[doc.id] || []).includes(candidate.id)}
                              onChange={() => toggleFileAccess(doc.id, candidate.id)}
                            />
                            <span className="table-avatar">{candidate.name.charAt(0).toUpperCase()}</span>
                            <div><strong>{candidate.name}</strong><small>@{candidate.username}</small></div>
                          </label>
                        ))}
                      </div>
                    )}
                    <div className="admin-access-actions">
                      <button className="secondary-button" onClick={() => setAccessDocumentId(null)}>Cancel</button>
                      <button className="primary-button compact-button" onClick={() => saveFileAccess(doc.id)}>Save access</button>
                    </div>
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  )
}
