import { useState } from 'react'
import { Ban, CalendarDays, FileKey, FileText, Mail, Pencil, Plus, ShieldCheck, Trash2, UserRound, Users } from 'lucide-react'
import AppShell from '../../components/layout/AppShell'
import { useAuth } from '../../context/AuthContext'
import { useDocuments } from '../../context/DocumentContext'

export default function UsersPage() {
  const { users, signup, updateUser, deleteUser } = useAuth()
  const { documents, adminRemoveDocument, removeDocumentsByOwner, updateDocumentPassword, adminUpdateDocumentAccess } = useDocuments()
  const [selectedUserId, setSelectedUserId] = useState(null)
  const [showCreate, setShowCreate] = useState(false)
  const selectedUser = users.find((user) => user.id === selectedUserId)

  const removeUser = (userId) => {
    removeDocumentsByOwner(userId)
    deleteUser(userId)
    setSelectedUserId(null)
  }

  return (
    <AppShell title="Registered users" subtitle="View every account created in the portal">
      <div className="admin-summary-row"><div className="stat-card"><span><Users size={21} /></span><div><strong>{users.length}</strong><p>Total registered users</p></div></div><button className="primary-button compact-button" onClick={() => setShowCreate(true)}><Plus size={17} /> Create user</button></div>
      <section className="users-card admin-users-section">
        <div className="table-heading"><div><h2>All users</h2><p>Accounts registered through the sign-up page.</p></div></div>
        {users.length === 0 ? (
          <div className="empty-state"><span><UserRound size={25} /></span><h3>No users yet</h3><p>Newly registered users will appear here.</p></div>
        ) : <div className="admin-user-grid">{users.map((user) => (
          <article className="admin-user-card clickable-card" key={user.id} onClick={() => setSelectedUserId(user.id)} tabIndex="0" role="button" onKeyDown={(event) => (event.key === 'Enter' || event.key === ' ') && setSelectedUserId(user.id)}>
            <div className="admin-user-head"><span className="admin-avatar">{user.name.charAt(0).toUpperCase()}</span><span className={user.canUpload === false ? 'blocked-badge' : 'status-badge'}>{user.canUpload === false ? 'Upload blocked' : 'Active'}</span></div>
            <h3>{user.name}</h3><p>@{user.username}</p>
            <div className="admin-user-details"><span><Mail size={15} />{user.email}</span><span><CalendarDays size={15} />Joined {new Intl.DateTimeFormat('en', { dateStyle: 'medium' }).format(new Date(user.createdAt))}</span></div>
          </article>
        ))}</div>}
      </section>
      {showCreate && <CreateUserModal signup={signup} onClose={() => setShowCreate(false)} />}
      {selectedUser && <ManageUserModal user={selectedUser} users={users} documents={documents.filter((document) => document.ownerId === selectedUser.id)} onClose={() => setSelectedUserId(null)} onUpdate={updateUser} onDelete={removeUser} onDeleteDocument={adminRemoveDocument} onPasswordChange={updateDocumentPassword} onAccessChange={adminUpdateDocumentAccess} />}
    </AppShell>
  )
}

function CreateUserModal({ signup, onClose }) {
  const [form, setForm] = useState({ name: '', username: '', email: '', password: '' })
  const [error, setError] = useState('')
  const submit = (event) => {
    event.preventDefault()
    setError('')
    if (form.password.length < 6) return setError('Password must be at least 6 characters.')
    try { signup(form); onClose() } catch (err) { setError(err.message) }
  }
  return <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}><div className="modal-card small-admin-modal" role="dialog" aria-modal="true"><div className="modal-heading"><div><span className="section-label">Administration</span><h2>Create user</h2><p>Add a user account manually.</p></div><button className="modal-close" onClick={onClose}>×</button></div><form className="auth-form" onSubmit={submit}>{error && <div className="form-alert">{error}</div>}<div className="field-row"><label className="form-field"><span>Full name</span><input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required /></label><label className="form-field"><span>Username</span><input value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} required /></label></div><label className="form-field"><span>Email</span><input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required /></label><label className="form-field"><span>Login password</span><input type="password" minLength="6" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required /></label><div className="modal-actions"><button type="button" className="secondary-button" onClick={onClose}>Cancel</button><button className="primary-button compact-button">Create user</button></div></form></div></div>
}

function ManageUserModal({ user, users, documents, onClose, onUpdate, onDelete, onDeleteDocument, onPasswordChange, onAccessChange }) {
  const [form, setForm] = useState({ username: user.username, password: '' })
  const [filePasswords, setFilePasswords] = useState({})
  const [error, setError] = useState('')
  const [accessDocumentId, setAccessDocumentId] = useState(null)
  const [accessSelections, setAccessSelections] = useState({})
  const saveUser = (event) => {
    event.preventDefault(); setError('')
    if (form.password && form.password.length < 6) return setError('A new password must be at least 6 characters.')
    try { onUpdate(user.id, { username: form.username, ...(form.password ? { password: form.password } : {}) }); setForm((value) => ({ ...value, password: '' })) } catch (err) { setError(err.message) }
  }
  const confirmDelete = () => window.confirm(`Delete ${user.name} and all documents uploaded by this user?`) && onDelete(user.id)
  const openAccessManager = (document) => {
    setAccessSelections((current) => ({ ...current, [document.id]: document.allowedUserIds || [] }))
    setAccessDocumentId((current) => current === document.id ? null : document.id)
  }
  const toggleFileAccess = (documentId, userId) => setAccessSelections((current) => {
    const selected = current[documentId] || []
    return { ...current, [documentId]: selected.includes(userId) ? selected.filter((id) => id !== userId) : [...selected, userId] }
  })
  const saveFileAccess = (documentId) => {
    onAccessChange(documentId, accessSelections[documentId] || [])
    setAccessDocumentId(null)
  }
  const accessUsers = users.filter((candidate) => candidate.id !== user.id)
  return <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}><div className="modal-card manage-user-modal" role="dialog" aria-modal="true"><div className="modal-heading"><div><span className="section-label">User settings</span><h2>{user.name}</h2><p>Manage account access and uploaded documents.</p></div><button className="modal-close" onClick={onClose}>×</button></div>
    <div className="manage-user-profile"><span className="admin-avatar">{user.name.charAt(0).toUpperCase()}</span><div><strong>{user.name}</strong><span>{user.email}</span></div><span className={user.canUpload === false ? 'blocked-badge' : 'status-badge'}>{user.canUpload === false ? 'Upload blocked' : 'Active'}</span></div>
    <form className="user-settings-form" onSubmit={saveUser}>{error && <div className="form-alert full-row">{error}</div>}<label className="form-field"><span>Username</span><input value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} required /></label><label className="form-field"><span>New login password</span><input type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} placeholder="Leave blank to keep current" /></label><button className="secondary-button" type="submit"><Pencil size={15} /> Save account</button></form>
    <div className="admin-control-row"><button className={user.canUpload === false ? 'restore-button' : 'warning-button'} onClick={() => onUpdate(user.id, { canUpload: user.canUpload === false })}>{user.canUpload === false ? <ShieldCheck size={16} /> : <Ban size={16} />}{user.canUpload === false ? 'Allow uploads' : 'Block uploads'}</button><button className="danger-button" onClick={confirmDelete}><Trash2 size={16} /> Delete user</button></div>
    <div className="managed-files"><div className="managed-files-title"><span><FileText size={17} /> Uploaded documents</span><small>{documents.length} file{documents.length === 1 ? '' : 's'}</small></div>{documents.length === 0 ? <p className="no-managed-files">This user has not uploaded any documents.</p> : documents.map((document) => <div className="managed-file-item" key={document.id}><div className="managed-file-row"><span className="file-icon"><FileText size={18} /></span><div className="managed-file-info"><strong>{document.name}</strong><small>{document.visibility} · {(document.allowedUserIds || []).length} direct access</small></div>{document.visibility === 'public' && <><button className={`manage-access-button ${accessDocumentId === document.id ? 'active' : ''}`} onClick={() => openAccessManager(document)}><Users size={15} /> Access</button><div className="file-password-control"><input type="password" placeholder="New file password" value={filePasswords[document.id] || ''} onChange={(e) => setFilePasswords({ ...filePasswords, [document.id]: e.target.value })} /><button disabled={(filePasswords[document.id] || '').length < 4} onClick={() => { onPasswordChange(document.id, filePasswords[document.id]); setFilePasswords({ ...filePasswords, [document.id]: '' }) }} title="Change document password"><FileKey size={15} /></button></div></>}<button className="delete-file-button" onClick={() => window.confirm(`Delete ${document.name}?`) && onDeleteDocument(document.id)}><Trash2 size={15} /></button></div>{document.visibility === 'public' && accessDocumentId === document.id && <div className="admin-file-access"><div className="admin-file-access-heading"><div><strong>Password-free access</strong><span>Select users who can open this file without its password.</span></div><small>{(accessSelections[document.id] || []).length} selected</small></div>{accessUsers.length === 0 ? <div className="no-users-note">No other users are available.</div> : <div className="admin-access-grid">{accessUsers.map((candidate) => <label key={candidate.id}><input type="checkbox" checked={(accessSelections[document.id] || []).includes(candidate.id)} onChange={() => toggleFileAccess(document.id, candidate.id)} /><span className="table-avatar">{candidate.name.charAt(0).toUpperCase()}</span><div><strong>{candidate.name}</strong><small>@{candidate.username}</small></div></label>)}</div>}<div className="admin-access-actions"><button className="secondary-button" onClick={() => setAccessDocumentId(null)}>Cancel</button><button className="primary-button compact-button" onClick={() => saveFileAccess(document.id)}>Save access</button></div></div>}</div>)}</div>
  </div></div>
}
