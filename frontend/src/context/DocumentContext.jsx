import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { apiDownloadDocument, apiRequest } from '../api/client'
import { useAuth } from './AuthContext'

const DocumentContext = createContext(null)

export function DocumentProvider({ children }) {
  const { currentUser } = useAuth()
  const [documents, setDocuments] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const fetchDocuments = useCallback(async (filters = {}) => {
    if (!currentUser) {
      setDocuments([])
      return []
    }
    setLoading(true)
    setError('')
    try {
      const params = new URLSearchParams()
      if (filters.q) params.set('q', filters.q)
      if (filters.visibility) params.set('visibility', filters.visibility)
      if (filters.document_type) params.set('document_type', filters.document_type)
      if (filters.shared_only) params.set('shared_only', 'true')
      const query = params.toString()
      const data = await apiRequest(`/api/documents${query ? `?${query}` : ''}`)
      setDocuments(data)
      return data
    } catch (err) {
      setError(err.message || 'Failed to load documents.')
      throw err
    } finally {
      setLoading(false)
    }
  }, [currentUser])

  useEffect(() => {
    if (!currentUser) {
      setDocuments([])
      setError('')
      setLoading(false)
      return
    }
    if (currentUser.role !== 'admin') {
      fetchDocuments().catch(() => {})
    }
  }, [currentUser, fetchDocuments])

  const uploadDocument = useCallback(async ({
    file,
    visibility = 'private',
    password = '',
    allowedUserIds = [],
    documentType = 'other',
  }) => {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('visibility', visibility)
    formData.append('document_type', documentType)
    if (visibility === 'public' && password) {
      formData.append('password', password)
    }
    if (allowedUserIds.length > 0) {
      formData.append('allowed_user_ids', JSON.stringify(allowedUserIds))
    }

    const created = await apiRequest('/api/documents', {
      method: 'POST',
      body: formData,
    })
    setDocuments((prev) => [created, ...prev])
    return created
  }, [])

  const downloadDocument = useCallback(async (doc, password = null) => {
    const { blob, filename } = await apiDownloadDocument(doc.id, doc.name, password)
    const objectUrl = URL.createObjectURL(blob)
    const link = window.document.createElement('a')
    link.href = objectUrl
    link.download = filename
    window.document.body.appendChild(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(objectUrl), 1000)
  }, [])

  const verifyDocument = useCallback(async (docId) => {
    return apiRequest(`/api/documents/${docId}/verify`)
  }, [])

  const updateDocumentSettings = useCallback(async (docId, settings) => {
    const updated = await apiRequest(`/api/documents/${docId}`, {
      method: 'PATCH',
      body: settings,
    })
    setDocuments((prev) => prev.map((doc) => (doc.id === docId ? updated : doc)))
    return updated
  }, [])

  const removeDocument = useCallback(async (docId) => {
    await apiRequest(`/api/documents/${docId}`, { method: 'DELETE' })
    setDocuments((prev) => prev.filter((doc) => doc.id !== docId))
  }, [])

  const listPermissions = useCallback(async (docId) => {
    return apiRequest(`/api/sharing/documents/${docId}/permissions`)
  }, [])

  const grantPermission = useCallback(async (docId, userId) => {
    return apiRequest(`/api/sharing/documents/${docId}/permissions`, {
      method: 'POST',
      body: { user_id: userId, permission: 'viewer' },
    })
  }, [])

  const revokePermission = useCallback(async (docId, userId) => {
    return apiRequest(`/api/sharing/documents/${docId}/permissions/${userId}`, {
      method: 'DELETE',
    })
  }, [])

  const value = useMemo(() => ({
    documents,
    loading,
    error,
    fetchDocuments,
    uploadDocument,
    downloadDocument,
    verifyDocument,
    updateDocumentSettings,
    removeDocument,
    listPermissions,
    grantPermission,
    revokePermission,
  }), [
    documents,
    loading,
    error,
    fetchDocuments,
    uploadDocument,
    downloadDocument,
    verifyDocument,
    updateDocumentSettings,
    removeDocument,
    listPermissions,
    grantPermission,
    revokePermission,
  ])

  return <DocumentContext.Provider value={value}>{children}</DocumentContext.Provider>
}

export function useDocuments() {
  const context = useContext(DocumentContext)
  if (!context) throw new Error('useDocuments must be used inside DocumentProvider')
  return context
}
