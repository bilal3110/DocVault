import { createContext, useContext, useMemo, useState } from 'react'

const DOCUMENTS_KEY = 'accessly_documents'
const DocumentContext = createContext(null)

const readDocuments = () => {
  try {
    return JSON.parse(localStorage.getItem(DOCUMENTS_KEY) || '[]')
  } catch {
    return []
  }
}

export function DocumentProvider({ children }) {
  const [documents, setDocuments] = useState(readDocuments)

  const saveDocuments = (nextDocuments) => {
    setDocuments(nextDocuments)
    localStorage.setItem(DOCUMENTS_KEY, JSON.stringify(nextDocuments))
  }

  const uploadDocument = (document) => {
    const nextDocument = {
      ...document,
      id: crypto.randomUUID(),
      createdAt: new Date().toISOString(),
    }
    saveDocuments([nextDocument, ...documents])
    return nextDocument
  }

  const removeDocument = (documentId, ownerId) => {
    saveDocuments(documents.filter((document) => !(document.id === documentId && document.ownerId === ownerId)))
  }

  const adminRemoveDocument = (documentId) => {
    saveDocuments(documents.filter((document) => document.id !== documentId))
  }

  const removeDocumentsByOwner = (ownerId) => {
    saveDocuments(documents.filter((document) => document.ownerId !== ownerId))
  }

  const updateDocumentPassword = (documentId, password) => {
    saveDocuments(documents.map((document) => document.id === documentId ? { ...document, password } : document))
  }

  const updateDocumentSettings = (documentId, settings, ownerId) => {
    saveDocuments(documents.map((document) => document.id === documentId && document.ownerId === ownerId ? { ...document, ...settings } : document))
  }

  const adminUpdateDocumentAccess = (documentId, allowedUserIds) => {
    saveDocuments(documents.map((document) => document.id === documentId ? { ...document, allowedUserIds } : document))
  }

  const value = useMemo(() => ({ documents, uploadDocument, removeDocument, adminRemoveDocument, removeDocumentsByOwner, updateDocumentPassword, updateDocumentSettings, adminUpdateDocumentAccess }), [documents])
  return <DocumentContext.Provider value={value}>{children}</DocumentContext.Provider>
}

export function useDocuments() {
  const context = useContext(DocumentContext)
  if (!context) throw new Error('useDocuments must be used inside DocumentProvider')
  return context
}
