import { useMemo, useState } from 'react'
import { Download, FileText, Globe2, LockKeyhole, Pencil, Plus, Trash2, UnlockKeyhole, Users } from 'lucide-react'
import AppShell from '../../components/layout/AppShell'
import { useAuth } from '../../context/AuthContext'
import { useDocuments } from '../../context/DocumentContext'

const MAX_FILE_SIZE = 2 * 1024 * 1024

const formatBytes = (bytes) => {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

const readFile = (file) => new Promise((resolve, reject) => {
  const reader = new FileReader()
  reader.onload = () => resolve(reader.result)
  reader.onerror = () => reject(new Error('The selected file could not be read.'))
  reader.readAsDataURL(file)
})

export default function DashboardPage() {
  const { currentUser, users } = useAuth()
  const { documents, uploadDocument, removeDocument, updateDocumentSettings } = useDocuments()
  const [showUpload, setShowUpload] = useState(false)
  const [activeDocument, setActiveDocument] = useState(null)
  const [editDocument, setEditDocument] = useState(null)
  const [activeFilter, setActiveFilter] = useState('public')
  const [password, setPassword] = useState('')
  const [unlockError, setUnlockError] = useState('')

  const visibleDocuments = useMemo(() => documents.filter((document) => (
    document.ownerId === currentUser.id || document.visibility === 'public'
  )), [documents, currentUser.id])

  const filteredDocuments = useMemo(() => visibleDocuments.filter((document) => {
    if (activeFilter === 'private') return document.visibility === 'private' && document.ownerId === currentUser.id
    if (activeFilter === 'free') return document.visibility === 'public' && document.ownerId !== currentUser.id && document.allowedUserIds?.includes(currentUser.id)
    return document.visibility === 'public'
  }), [visibleDocuments, activeFilter, currentUser.id])

  const filterCounts = {
    public: visibleDocuments.filter((document) => document.visibility === 'public').length,
    private: visibleDocuments.filter((document) => document.visibility === 'private' && document.ownerId === currentUser.id).length,
    free: visibleDocuments.filter((document) => document.visibility === 'public' && document.ownerId !== currentUser.id && document.allowedUserIds?.includes(currentUser.id)).length,
  }

  const canOpenWithoutPassword = (document) => (
    document.ownerId === currentUser.id || !document.password || document.allowedUserIds?.includes(currentUser.id)
  )

  const openDocument = (document) => {
    if (canOpenWithoutPassword(document)) return downloadDocument(document)
    setPassword('')
    setUnlockError('')
    setActiveDocument(document)
  }

  const downloadDocument = (document) => {
    const link = window.document.createElement('a')
    link.href = document.dataUrl
    link.download = document.name
    link.click()
    setActiveDocument(null)
  }

  const unlockDocument = (event) => {
    event.preventDefault()
    if (password !== activeDocument.password) return setUnlockError('Incorrect document password.')
    downloadDocument(activeDocument)
  }

  return (
    <AppShell title="Documents" subtitle="Upload, protect, and share your files">
      <div className="dashboard-actions">
        <div><h2>Your document space</h2><p>Public files can be discovered by everyone. Private files stay with you.</p></div>
        <button className="primary-button compact-button" disabled={currentUser.canUpload === false} onClick={() => setShowUpload(true)}><Plus size={18} /> {currentUser.canUpload === false ? 'Uploads blocked' : 'Upload document'}</button>
      </div>

      <div className="document-filters" aria-label="Document filters">
        <button className={activeFilter === 'public' ? 'active' : ''} onClick={() => setActiveFilter('public')}><span className="filter-icon public"><Globe2 size={18} /></span><div><strong>Public</strong><small>Visible to all users</small></div><b>{filterCounts.public}</b></button>
        <button className={activeFilter === 'private' ? 'active' : ''} onClick={() => setActiveFilter('private')}><span className="filter-icon private"><LockKeyhole size={18} /></span><div><strong>Private</strong><small>Only your documents</small></div><b>{filterCounts.private}</b></button>
        <button className={activeFilter === 'free' ? 'active' : ''} onClick={() => setActiveFilter('free')}><span className="filter-icon free"><UnlockKeyhole size={18} /></span><div><strong>Free access</strong><small>Shared with you</small></div><b>{filterCounts.free}</b></button>
      </div>

      {filteredDocuments.length === 0 ? (
        <section className="document-empty">
          <span><FileText size={28} /></span><h3>No documents yet</h3>
          <p>{activeFilter === 'free' ? 'No documents have been shared with you for password-free access.' : activeFilter === 'private' ? 'You have no private documents.' : 'No public documents are available yet.'}</p>
          {currentUser.canUpload !== false && activeFilter !== 'free' && <button className="secondary-button" onClick={() => setShowUpload(true)}><Plus size={17} /> Upload document</button>}
        </section>
      ) : (
        <section className="document-grid">
          {filteredDocuments.map((document) => {
            const isOwner = document.ownerId === currentUser.id
            const hasFreeAccess = canOpenWithoutPassword(document)
            return (
              <article className="document-card" key={document.id}>
                <div className="document-card-top">
                  <span className="file-icon"><FileText size={23} /></span>
                  <span className={`visibility-pill ${document.visibility}`}>
                    {document.visibility === 'public' ? <Globe2 size={13} /> : <LockKeyhole size={13} />}
                    {document.visibility}
                  </span>
                </div>
                <h3 title={document.name}>{document.name}</h3>
                <p>{formatBytes(document.size)} · Uploaded by {isOwner ? 'you' : document.ownerName}</p>
                <div className="access-note">
                  {hasFreeAccess ? <><UnlockKeyhole size={15} /> Password-free access</> : <><LockKeyhole size={15} /> Password required</>}
                </div>
                <div className="document-card-actions">
                  <button onClick={() => openDocument(document)}><Download size={16} /> Open file</button>
                  {isOwner && <button className="edit-icon" aria-label={`Edit settings for ${document.name}`} onClick={() => setEditDocument(document)}><Pencil size={16} /></button>}
                  {isOwner && <button className="delete-icon" aria-label={`Delete ${document.name}`} onClick={() => removeDocument(document.id, currentUser.id)}><Trash2 size={16} /></button>}
                </div>
              </article>
            )
          })}
        </section>
      )}

      {showUpload && <UploadModal users={users} currentUser={currentUser} onClose={() => setShowUpload(false)} onUpload={uploadDocument} />}
      {editDocument && <EditDocumentModal document={editDocument} users={users} currentUser={currentUser} onClose={() => setEditDocument(null)} onSave={updateDocumentSettings} />}
      {activeDocument && (
        <div className="modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && setActiveDocument(null)}>
          <div className="modal-card small-modal" role="dialog" aria-modal="true" aria-labelledby="unlock-title">
            <span className="modal-icon"><LockKeyhole size={22} /></span>
            <h2 id="unlock-title">Protected document</h2>
            <p>Enter the password set by the document owner to open <strong>{activeDocument.name}</strong>.</p>
            <form onSubmit={unlockDocument} className="auth-form">
              {unlockError && <div className="form-alert">{unlockError}</div>}
              <label className="form-field"><span>Document password</span><input autoFocus type="password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Enter password" required /></label>
              <div className="modal-actions"><button type="button" className="secondary-button" onClick={() => setActiveDocument(null)}>Cancel</button><button className="primary-button compact-button" type="submit">Unlock file</button></div>
            </form>
          </div>
        </div>
      )}
    </AppShell>
  )
}

function EditDocumentModal({ document, users, currentUser, onClose, onSave }) {
  const [visibility, setVisibility] = useState(document.visibility)
  const [newPassword, setNewPassword] = useState(document.password || '')
  const [allowedUserIds, setAllowedUserIds] = useState(document.allowedUserIds || [])
  const otherUsers = users.filter((user) => user.id !== currentUser.id)
  const submit = (event) => {
    event.preventDefault()
    onSave(document.id, {
      visibility,
      password: visibility === 'public' ? newPassword : '',
      allowedUserIds: visibility === 'public' ? allowedUserIds : [],
    }, currentUser.id)
    onClose()
  }
  const toggleUser = (userId) => setAllowedUserIds((selected) => selected.includes(userId) ? selected.filter((id) => id !== userId) : [...selected, userId])
  return <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}><div className="modal-card edit-document-modal" role="dialog" aria-modal="true"><div className="modal-heading"><div><span className="section-label">File settings</span><h2>Edit document access</h2><p>Update visibility and access for <strong>{document.name}</strong>.</p></div><button className="modal-close" onClick={onClose}>×</button></div><form className="auth-form" onSubmit={submit}>
    <fieldset className="visibility-options"><legend>Visibility</legend><label className={visibility === 'private' ? 'selected' : ''}><input type="radio" name="edit-visibility" value="private" checked={visibility === 'private'} onChange={() => setVisibility('private')} /><span><LockKeyhole size={18} /></span><div><strong>Private</strong><small>Only you can see and open this file.</small></div></label><label className={visibility === 'public' ? 'selected' : ''}><input type="radio" name="edit-visibility" value="public" checked={visibility === 'public'} onChange={() => setVisibility('public')} /><span><Globe2 size={18} /></span><div><strong>Public</strong><small>All registered users can discover this file.</small></div></label></fieldset>
    {visibility === 'public' && <><label className="form-field"><span>Document password <em>Optional</em></span><input autoFocus type="password" value={newPassword} onChange={(event) => setNewPassword(event.target.value)} placeholder="Leave empty for open access" /></label><div className="password-help">Removing the password lets every registered user open the file. Selected users below can always open it without a password.</div><div className="access-picker"><div className="access-picker-title"><span><Users size={16} /> Password-free access</span><small>{allowedUserIds.length} selected</small></div><p>Select or unselect users to give or remove direct access.</p>{otherUsers.length === 0 ? <div className="no-users-note">No other registered users are available yet.</div> : <div className="user-check-list">{otherUsers.map((user) => <label key={user.id}><input type="checkbox" checked={allowedUserIds.includes(user.id)} onChange={() => toggleUser(user.id)} /><span className="table-avatar">{user.name.charAt(0).toUpperCase()}</span><div><strong>{user.name}</strong><small>@{user.username}</small></div></label>)}</div>}</div></>}
    <div className="modal-actions"><button type="button" className="secondary-button" onClick={onClose}>Cancel</button><button className="primary-button compact-button">Save settings</button></div></form></div></div>
}

function UploadModal({ users, currentUser, onClose, onUpload }) {
  const [file, setFile] = useState(null)
  const [visibility, setVisibility] = useState('private')
  const [documentPassword, setDocumentPassword] = useState('')
  const [allowedUserIds, setAllowedUserIds] = useState([])
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const otherUsers = users.filter((user) => user.id !== currentUser.id)

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    if (!file) return setError('Select a document to upload.')
    if (file.size > MAX_FILE_SIZE) return setError('For this frontend demo, files must be 2 MB or smaller.')
    if (visibility === 'public' && documentPassword.length < 4) return setError('Public documents need a password of at least 4 characters.')
    setSaving(true)
    try {
      const dataUrl = await readFile(file)
      onUpload({
        name: file.name,
        type: file.type || 'application/octet-stream',
        size: file.size,
        dataUrl,
        visibility,
        password: visibility === 'public' ? documentPassword : '',
        allowedUserIds: visibility === 'public' ? allowedUserIds : [],
        ownerId: currentUser.id,
        ownerName: currentUser.name,
      })
      onClose()
    } catch (err) {
      setError(err.message || 'Unable to save this document.')
      setSaving(false)
    }
  }

  const toggleUser = (userId) => setAllowedUserIds((selected) => (
    selected.includes(userId) ? selected.filter((id) => id !== userId) : [...selected, userId]
  ))

  return (
    <div className="modal-backdrop" role="presentation" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <div className="modal-card" role="dialog" aria-modal="true" aria-labelledby="upload-title">
        <div className="modal-heading"><div><span className="section-label">New document</span><h2 id="upload-title">Upload and protect</h2><p>Choose who can discover and access this file.</p></div><button className="modal-close" onClick={onClose} aria-label="Close">×</button></div>
        <form className="auth-form" onSubmit={submit}>
          {error && <div className="form-alert">{error}</div>}
          <label className="file-drop">
            <FileText size={24} />
            <strong>{file ? file.name : 'Choose a document'}</strong>
            <span>{file ? formatBytes(file.size) : 'Any document up to 2 MB'}</span>
            <input type="file" onChange={(event) => setFile(event.target.files[0] || null)} />
          </label>

          <fieldset className="visibility-options">
            <legend>Visibility</legend>
            <label className={visibility === 'private' ? 'selected' : ''}><input type="radio" name="visibility" value="private" checked={visibility === 'private'} onChange={(event) => setVisibility(event.target.value)} /><span><LockKeyhole size={18} /></span><div><strong>Private</strong><small>Only you can see and access this document.</small></div></label>
            <label className={visibility === 'public' ? 'selected' : ''}><input type="radio" name="visibility" value="public" checked={visibility === 'public'} onChange={(event) => setVisibility(event.target.value)} /><span><Globe2 size={18} /></span><div><strong>Public</strong><small>All users can see it, but a password is required.</small></div></label>
          </fieldset>

          {visibility === 'public' && <>
            <label className="form-field"><span>Document password</span><input type="password" minLength="4" value={documentPassword} onChange={(event) => setDocumentPassword(event.target.value)} placeholder="At least 4 characters" required /></label>
            <div className="access-picker">
              <div className="access-picker-title"><span><Users size={16} /> Password-free access</span><small>Optional</small></div>
              <p>Selected users can open this document without its password.</p>
              {otherUsers.length === 0 ? <div className="no-users-note">No other registered users are available yet.</div> : (
                <div className="user-check-list">{otherUsers.map((user) => <label key={user.id}><input type="checkbox" checked={allowedUserIds.includes(user.id)} onChange={() => toggleUser(user.id)} /><span className="table-avatar">{user.name.charAt(0).toUpperCase()}</span><div><strong>{user.name}</strong><small>@{user.username}</small></div></label>)}</div>
              )}
            </div>
          </>}

          <div className="modal-actions"><button type="button" className="secondary-button" onClick={onClose}>Cancel</button><button className="primary-button compact-button" type="submit" disabled={saving}>{saving ? 'Uploading…' : 'Upload document'}</button></div>
        </form>
      </div>
    </div>
  )
}
