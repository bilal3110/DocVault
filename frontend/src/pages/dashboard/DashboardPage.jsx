import { useEffect, useMemo, useState } from 'react'
import {
  CheckCircle2,
  Download,
  FileText,
  Globe2,
  LockKeyhole,
  Pencil,
  Plus,
  Search,
  ShieldAlert,
  ShieldCheck,
  Trash2,
  UnlockKeyhole,
  Users,
} from 'lucide-react'
import AppShell from '../../components/layout/AppShell'
import { useAuth } from '../../context/AuthContext'
import { useDocuments } from '../../context/DocumentContext'

const MAX_FILE_SIZE = 2 * 1024 * 1024
const DOCUMENT_TYPES = [
  { value: 'other', label: 'General Document' },
  { value: 'transcript', label: 'Transcript' },
  { value: 'certificate', label: 'Certificate' },
  { value: 'assignment', label: 'Assignment' },
]

const formatBytes = (bytes) => {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

export default function DashboardPage() {
  const { currentUser, shareTargets, refreshShareTargets } = useAuth()
  const {
    documents,
    loading,
    error,
    fetchDocuments,
    uploadDocument,
    downloadDocument,
    verifyDocument,
    removeDocument,
    updateDocumentSettings,
  } = useDocuments()

  const [showUpload, setShowUpload] = useState(false)
  const [activeDocument, setActiveDocument] = useState(null)
  const [editDocument, setEditDocument] = useState(null)
  const [activeFilter, setActiveFilter] = useState('public')
  const [searchQuery, setSearchQuery] = useState('')
  const [typeFilter, setTypeFilter] = useState('')
  const [password, setPassword] = useState('')
  const [unlockError, setUnlockError] = useState('')
  const [unlocking, setUnlocking] = useState(false)
  const [actionBanner, setActionBanner] = useState(null)

  useEffect(() => {
    refreshShareTargets().catch(() => {})
  }, [refreshShareTargets])

  const searchedDocuments = useMemo(() => {
    const q = searchQuery.trim().toLowerCase()
    return documents.filter((doc) => {
      if (q && !doc.name.toLowerCase().includes(q)) return false
      if (typeFilter && doc.document_type !== typeFilter) return false
      return true
    })
  }, [documents, searchQuery, typeFilter])

  const filteredDocuments = useMemo(() => searchedDocuments.filter((doc) => {
    if (activeFilter === 'private') {
      return doc.visibility === 'private' && doc.owner_id === currentUser.id
    }
    if (activeFilter === 'free') {
      return Boolean(doc.shared_with_me)
    }
    return doc.visibility === 'public'
  }), [searchedDocuments, activeFilter, currentUser.id])

  const filterCounts = useMemo(() => ({
    public: searchedDocuments.filter((doc) => doc.visibility === 'public').length,
    private: searchedDocuments.filter((doc) => doc.visibility === 'private' && doc.owner_id === currentUser.id).length,
    free: searchedDocuments.filter((doc) => Boolean(doc.shared_with_me)).length,
  }), [searchedDocuments, currentUser.id])

  const openDocument = async (doc) => {
    setActionBanner(null)
    if (doc.can_open_without_password) {
      try {
        await downloadDocument(doc)
      } catch (err) {
        setActionBanner({ type: 'error', message: err.message || 'Unable to download document.' })
      }
      return
    }
    setPassword('')
    setUnlockError('')
    setActiveDocument(doc)
  }

  const unlockDocument = async (event) => {
    event.preventDefault()
    setUnlockError('')
    setUnlocking(true)
    try {
      await downloadDocument(activeDocument, password)
      setActiveDocument(null)
      setPassword('')
    } catch (err) {
      setUnlockError(err.message || 'Incorrect document password.')
    } finally {
      setUnlocking(false)
    }
  }

  const handleVerifyIntegrity = async (doc) => {
    setActionBanner(null)
    try {
      const result = await verifyDocument(doc.id)
      setActionBanner({
        type: result.integrity_valid ? 'success' : 'error',
        message: `${result.name}: ${result.detail}`,
      })
    } catch (err) {
      setActionBanner({ type: 'error', message: err.message || 'Integrity verification failed.' })
    }
  }

  const handleDelete = async (doc) => {
    if (!window.confirm(`Delete "${doc.name}" permanently?`)) return
    setActionBanner(null)
    try {
      await removeDocument(doc.id)
      setActionBanner({ type: 'success', message: `Deleted "${doc.name}".` })
    } catch (err) {
      setActionBanner({ type: 'error', message: err.message || 'Could not delete document.' })
    }
  }

  const openUploadModal = async () => {
    await refreshShareTargets().catch(() => {})
    setShowUpload(true)
  }

  const openEditModal = async (doc) => {
    await refreshShareTargets().catch(() => {})
    setEditDocument(doc)
  }

  return (
    <AppShell title="Documents" subtitle="Upload, encrypt, verify, and share your files">
      <div className="dashboard-actions">
        <div>
          <h2>Your document space</h2>
          <p>Files are encrypted with AES-256-GCM and verified with SHA-256 on every download.</p>
        </div>
        <button
          className="primary-button compact-button"
          disabled={currentUser.can_upload === false}
          onClick={openUploadModal}
        >
          <Plus size={18} /> {currentUser.can_upload === false ? 'Uploads blocked' : 'Upload document'}
        </button>
      </div>

      <div className="document-filters" aria-label="Document filters">
        <button className={activeFilter === 'public' ? 'active' : ''} onClick={() => setActiveFilter('public')}>
          <span className="filter-icon public"><Globe2 size={18} /></span>
          <div><strong>Public</strong><small>Visible to all users</small></div>
          <b>{filterCounts.public}</b>
        </button>
        <button className={activeFilter === 'private' ? 'active' : ''} onClick={() => setActiveFilter('private')}>
          <span className="filter-icon private"><LockKeyhole size={18} /></span>
          <div><strong>Private</strong><small>Only your documents</small></div>
          <b>{filterCounts.private}</b>
        </button>
        <button className={activeFilter === 'free' ? 'active' : ''} onClick={() => setActiveFilter('free')}>
          <span className="filter-icon free"><UnlockKeyhole size={18} /></span>
          <div><strong>Free access</strong><small>Shared with you</small></div>
          <b>{filterCounts.free}</b>
        </button>
      </div>

      <div className="dashboard-toolbar">
        <label className="search-field">
          <Search size={16} />
          <input
            type="search"
            placeholder="Search documents by filename…"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            aria-label="Search documents"
          />
        </label>
        <select
          className="toolbar-select"
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          aria-label="Filter by document type"
        >
          <option value="">All document types</option>
          {DOCUMENT_TYPES.map((t) => (
            <option key={t.value} value={t.value}>{t.label}</option>
          ))}
        </select>
        <button
          type="button"
          className="secondary-button"
          onClick={() => fetchDocuments().catch(() => {})}
          disabled={loading}
        >
          {loading ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>

      {error && <div className="form-alert dashboard-banner" role="alert">{error}</div>}
      {actionBanner && (
        <div
          className={`${actionBanner.type === 'success' ? 'form-success' : 'form-alert'} dashboard-banner`}
          role="status"
        >
          {actionBanner.type === 'success' ? <CheckCircle2 size={16} /> : <ShieldAlert size={16} />}
          <span>{actionBanner.message}</span>
        </div>
      )}

      {loading && documents.length === 0 ? (
        <section className="document-empty">
          <span><FileText size={28} /></span>
          <h3>Loading your vault…</h3>
          <p>Fetching encrypted document metadata from the server.</p>
        </section>
      ) : filteredDocuments.length === 0 ? (
        <section className="document-empty">
          <span><FileText size={28} /></span>
          <h3>No documents yet</h3>
          <p>
            {activeFilter === 'free'
              ? 'No documents have been directly shared with you yet.'
              : activeFilter === 'private'
                ? 'You have no private documents matching these filters.'
                : 'No public documents are available yet.'}
          </p>
          {currentUser.can_upload !== false && activeFilter !== 'free' && (
            <button className="secondary-button" onClick={openUploadModal}>
              <Plus size={17} /> Upload document
            </button>
          )}
        </section>
      ) : (
        <section className="document-grid">
          {filteredDocuments.map((doc) => {
            const isOwner = doc.owner_id === currentUser.id
            const hasFreeAccess = doc.can_open_without_password
            return (
              <article className="document-card" key={doc.id}>
                <div className="document-card-top">
                  <span className="file-icon"><FileText size={23} /></span>
                  <span className={`visibility-pill ${doc.visibility}`}>
                    {doc.visibility === 'public' ? <Globe2 size={13} /> : <LockKeyhole size={13} />}
                    {doc.visibility}
                  </span>
                </div>
                <h3 title={doc.name}>{doc.name}</h3>
                <p>
                  {formatBytes(doc.size)} · {doc.document_type} · {isOwner ? 'Uploaded by you' : `By ${doc.owner_name}`}
                </p>
                <div className="access-note">
                  {hasFreeAccess
                    ? <><UnlockKeyhole size={15} /> {doc.shared_with_me ? 'Shared directly with you' : 'Password-free access'}</>
                    : <><LockKeyhole size={15} /> Password required</>}
                </div>
                <div className="document-card-actions">
                  <button onClick={() => openDocument(doc)}><Download size={16} /> Open file</button>
                  <button
                    className="verify-icon"
                    title="Verify AES-GCM & SHA-256 integrity"
                    aria-label={`Verify integrity of ${doc.name}`}
                    onClick={() => handleVerifyIntegrity(doc)}
                  >
                    <ShieldCheck size={16} />
                  </button>
                  {isOwner && (
                    <button
                      className="edit-icon"
                      aria-label={`Edit settings for ${doc.name}`}
                      onClick={() => openEditModal(doc)}
                    >
                      <Pencil size={16} />
                    </button>
                  )}
                  {isOwner && (
                    <button
                      className="delete-icon"
                      aria-label={`Delete ${doc.name}`}
                      onClick={() => handleDelete(doc)}
                    >
                      <Trash2 size={16} />
                    </button>
                  )}
                </div>
              </article>
            )
          })}
        </section>
      )}

      {showUpload && (
        <UploadModal
          users={shareTargets}
          onClose={() => setShowUpload(false)}
          onUpload={async (payload) => {
            const created = await uploadDocument(payload)
            setActionBanner({ type: 'success', message: `Encrypted & uploaded "${created.name}".` })
          }}
        />
      )}

      {editDocument && (
        <EditDocumentModal
          document={editDocument}
          users={shareTargets}
          onClose={() => setEditDocument(null)}
          onSave={async (docId, settings) => {
            const updated = await updateDocumentSettings(docId, settings)
            setActionBanner({ type: 'success', message: `Updated sharing settings for "${updated.name}".` })
          }}
        />
      )}

      {activeDocument && (
        <div
          className="modal-backdrop"
          role="presentation"
          onMouseDown={(event) => event.target === event.currentTarget && setActiveDocument(null)}
        >
          <div className="modal-card small-modal" role="dialog" aria-modal="true" aria-labelledby="unlock-title">
            <span className="modal-icon"><LockKeyhole size={22} /></span>
            <h2 id="unlock-title">Protected document</h2>
            <p>Enter the password set by the document owner to decrypt and open <strong>{activeDocument.name}</strong>.</p>
            <form onSubmit={unlockDocument} className="auth-form">
              {unlockError && <div className="form-alert" role="alert">{unlockError}</div>}
              <label className="form-field">
                <span>Document password</span>
                <input
                  autoFocus
                  type="password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder="Enter password"
                  required
                />
              </label>
              <div className="modal-actions">
                <button type="button" className="secondary-button" onClick={() => setActiveDocument(null)}>
                  Cancel
                </button>
                <button className="primary-button compact-button" type="submit" disabled={unlocking}>
                  {unlocking ? 'Decrypting…' : 'Unlock file'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AppShell>
  )
}

function EditDocumentModal({ document, users, onClose, onSave }) {
  const [visibility, setVisibility] = useState(document.visibility)
  const [documentType, setDocumentType] = useState(document.document_type || 'other')
  const [newPassword, setNewPassword] = useState('')
  const [clearPassword, setClearPassword] = useState(false)
  const [allowedUserIds, setAllowedUserIds] = useState(document.allowed_user_ids || [])
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    if (visibility === 'public' && !clearPassword && newPassword && newPassword.length < 4) {
      return setError('Document password must be at least 4 characters.')
    }

    const payload = {
      visibility,
      document_type: documentType,
      allowed_user_ids: allowedUserIds,
    }
    if (visibility === 'public') {
      if (clearPassword) {
        payload.password = ''
      } else if (newPassword) {
        payload.password = newPassword
      }
    }

    setSaving(true)
    try {
      await onSave(document.id, payload)
      onClose()
    } catch (err) {
      setError(err.message || 'Unable to update document settings.')
      setSaving(false)
    }
  }

  const toggleUser = (userId) =>
    setAllowedUserIds((selected) => (
      selected.includes(userId) ? selected.filter((id) => id !== userId) : [...selected, userId]
    ))

  return (
    <div
      className="modal-backdrop"
      onMouseDown={(event) => event.target === event.currentTarget && onClose()}
    >
      <div className="modal-card edit-document-modal" role="dialog" aria-modal="true">
        <div className="modal-heading">
          <div>
            <span className="section-label">File settings</span>
            <h2>Edit document access</h2>
            <p>Update visibility, type, and sharing permissions for <strong>{document.name}</strong>.</p>
          </div>
          <button className="modal-close" onClick={onClose} aria-label="Close">×</button>
        </div>

        <form className="auth-form" onSubmit={submit}>
          {error && <div className="form-alert" role="alert">{error}</div>}

          <label className="form-field">
            <span>Document category</span>
            <select
              className="form-select"
              value={documentType}
              onChange={(e) => setDocumentType(e.target.value)}
            >
              {DOCUMENT_TYPES.map((t) => (
                <option key={t.value} value={t.value}>{t.label}</option>
              ))}
            </select>
          </label>

          <fieldset className="visibility-options">
            <legend>Visibility</legend>
            <label className={visibility === 'private' ? 'selected' : ''}>
              <input
                type="radio"
                name="edit-visibility"
                value="private"
                checked={visibility === 'private'}
                onChange={() => setVisibility('private')}
              />
              <span><LockKeyhole size={18} /></span>
              <div><strong>Private</strong><small>Only you and selected users can see and open this file.</small></div>
            </label>
            <label className={visibility === 'public' ? 'selected' : ''}>
              <input
                type="radio"
                name="edit-visibility"
                value="public"
                checked={visibility === 'public'}
                onChange={() => setVisibility('public')}
              />
              <span><Globe2 size={18} /></span>
              <div><strong>Public</strong><small>All registered users can discover this file.</small></div>
            </label>
          </fieldset>

          {visibility === 'public' && (
            <>
              <label className="form-field">
                <span>
                  {document.has_password ? 'Change document password' : 'Set document password'}
                  <em>Optional</em>
                </span>
                <input
                  type="password"
                  value={newPassword}
                  disabled={clearPassword}
                  onChange={(event) => setNewPassword(event.target.value)}
                  placeholder={document.has_password ? 'Leave blank to keep existing password' : 'Leave empty for open access'}
                />
              </label>
              {document.has_password && (
                <label className="inline-check">
                  <input
                    type="checkbox"
                    checked={clearPassword}
                    onChange={(e) => {
                      setClearPassword(e.target.checked)
                      if (e.target.checked) setNewPassword('')
                    }}
                  />
                  <span>Remove password protection (allow open access to registered users)</span>
                </label>
              )}
            </>
          )}

          <div className="access-picker">
            <div className="access-picker-title">
              <span><Users size={16} /> {visibility === 'private' ? 'Direct viewer access' : 'Password-free access'}</span>
              <small>{allowedUserIds.length} selected</small>
            </div>
            <p>
              {visibility === 'private'
                ? 'Selected users can view and download this private document.'
                : 'Selected users can always open this public document without entering its password.'}
            </p>
            {users.length === 0 ? (
              <div className="no-users-note">No other active users are available yet.</div>
            ) : (
              <div className="user-check-list">
                {users.map((user) => (
                  <label key={user.id}>
                    <input
                      type="checkbox"
                      checked={allowedUserIds.includes(user.id)}
                      onChange={() => toggleUser(user.id)}
                    />
                    <span className="table-avatar">{user.name.charAt(0).toUpperCase()}</span>
                    <div><strong>{user.name}</strong><small>@{user.username}</small></div>
                  </label>
                ))}
              </div>
            )}
          </div>

          <div className="modal-actions">
            <button type="button" className="secondary-button" onClick={onClose}>Cancel</button>
            <button className="primary-button compact-button" type="submit" disabled={saving}>
              {saving ? 'Saving…' : 'Save settings'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

function UploadModal({ users, onClose, onUpload }) {
  const [file, setFile] = useState(null)
  const [visibility, setVisibility] = useState('private')
  const [documentType, setDocumentType] = useState('other')
  const [documentPassword, setDocumentPassword] = useState('')
  const [allowedUserIds, setAllowedUserIds] = useState([])
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const submit = async (event) => {
    event.preventDefault()
    setError('')
    if (!file) return setError('Select a document to upload.')
    if (file.size > MAX_FILE_SIZE) return setError('Files must be 2 MB or smaller.')
    if (visibility === 'public' && documentPassword && documentPassword.length < 4) {
      return setError('Public document password must be at least 4 characters.')
    }
    setSaving(true)
    try {
      await onUpload({
        file,
        visibility,
        documentType,
        password: visibility === 'public' ? documentPassword : '',
        allowedUserIds,
      })
      onClose()
    } catch (err) {
      setError(err.message || 'Unable to upload this document.')
      setSaving(false)
    }
  }

  const toggleUser = (userId) =>
    setAllowedUserIds((selected) => (
      selected.includes(userId) ? selected.filter((id) => id !== userId) : [...selected, userId]
    ))

  return (
    <div
      className="modal-backdrop"
      role="presentation"
      onMouseDown={(event) => event.target === event.currentTarget && onClose()}
    >
      <div className="modal-card" role="dialog" aria-modal="true" aria-labelledby="upload-title">
        <div className="modal-heading">
          <div>
            <span className="section-label">New document</span>
            <h2 id="upload-title">Upload and protect</h2>
            <p>Supported: PDF, PNG, JPG, DOCX, XLSX, PPTX, DOC, XLS, PPT, TXT, CSV, MD (max 2 MB).</p>
          </div>
          <button className="modal-close" onClick={onClose} aria-label="Close">×</button>
        </div>

        <form className="auth-form" onSubmit={submit}>
          {error && <div className="form-alert" role="alert">{error}</div>}
          <label className="file-drop">
            <FileText size={24} />
            <strong>{file ? file.name : 'Choose a document'}</strong>
            <span>{file ? formatBytes(file.size) : 'Academic document up to 2 MB'}</span>
            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg,.docx,.xlsx,.pptx,.doc,.xls,.ppt,.txt,.csv,.md"
              onChange={(event) => setFile(event.target.files[0] || null)}
            />
          </label>

          <label className="form-field">
            <span>Document category</span>
            <select
              className="form-select"
              value={documentType}
              onChange={(e) => setDocumentType(e.target.value)}
            >
              {DOCUMENT_TYPES.map((t) => (
                <option key={t.value} value={t.value}>{t.label}</option>
              ))}
            </select>
          </label>

          <fieldset className="visibility-options">
            <legend>Visibility</legend>
            <label className={visibility === 'private' ? 'selected' : ''}>
              <input
                type="radio"
                name="visibility"
                value="private"
                checked={visibility === 'private'}
                onChange={(event) => setVisibility(event.target.value)}
              />
              <span><LockKeyhole size={18} /></span>
              <div><strong>Private</strong><small>Only you and shared users can see and access this document.</small></div>
            </label>
            <label className={visibility === 'public' ? 'selected' : ''}>
              <input
                type="radio"
                name="visibility"
                value="public"
                checked={visibility === 'public'}
                onChange={(event) => setVisibility(event.target.value)}
              />
              <span><Globe2 size={18} /></span>
              <div><strong>Public</strong><small>All users can discover it; optionally protect with a password.</small></div>
            </label>
          </fieldset>

          {visibility === 'public' && (
            <label className="form-field">
              <span>Document password <em>Optional</em></span>
              <input
                type="password"
                value={documentPassword}
                onChange={(event) => setDocumentPassword(event.target.value)}
                placeholder="At least 4 characters (or leave empty)"
              />
            </label>
          )}

          <div className="access-picker">
            <div className="access-picker-title">
              <span><Users size={16} /> {visibility === 'private' ? 'Share with specific users' : 'Password-free access'}</span>
              <small>Optional</small>
            </div>
            <p>
              {visibility === 'private'
                ? 'Selected users receive viewer access to this private file.'
                : 'Selected users can open this document without entering its password.'}
            </p>
            {users.length === 0 ? (
              <div className="no-users-note">No other active users are available yet.</div>
            ) : (
              <div className="user-check-list">
                {users.map((user) => (
                  <label key={user.id}>
                    <input
                      type="checkbox"
                      checked={allowedUserIds.includes(user.id)}
                      onChange={() => toggleUser(user.id)}
                    />
                    <span className="table-avatar">{user.name.charAt(0).toUpperCase()}</span>
                    <div><strong>{user.name}</strong><small>@{user.username}</small></div>
                  </label>
                ))}
              </div>
            )}
          </div>

          <div className="modal-actions">
            <button type="button" className="secondary-button" onClick={onClose}>Cancel</button>
            <button className="primary-button compact-button" type="submit" disabled={saving}>
              {saving ? 'Encrypting & Uploading…' : 'Upload document'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
