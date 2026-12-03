import { apiRequest } from './client'

export const adminApi = {
  listUsers: () => apiRequest('/api/admin/users'),
  createUser: (payload) => apiRequest('/api/admin/users', { method: 'POST', body: payload }),
  updateUser: (userId, payload) =>
    apiRequest(`/api/admin/users/${userId}`, { method: 'PATCH', body: payload }),
  assignRole: (userId, role) =>
    apiRequest(`/api/admin/users/${userId}/role`, { method: 'PUT', body: { role } }),
  deleteUser: (userId) =>
    apiRequest(`/api/admin/users/${userId}`, { method: 'DELETE' }),
  listUserDocuments: (userId) =>
    apiRequest(`/api/admin/users/${userId}/documents`),
  updatePublicDocumentPassword: (docId, password) =>
    apiRequest(`/api/admin/documents/${docId}/password`, {
      method: 'PATCH',
      body: { password },
    }),
  updatePublicDocumentAccess: (docId, allowedUserIds) =>
    apiRequest(`/api/admin/documents/${docId}/access`, {
      method: 'PUT',
      body: { allowed_user_ids: allowedUserIds },
    }),
  deleteDocument: (docId) =>
    apiRequest(`/api/admin/documents/${docId}`, { method: 'DELETE' }),
  listAuditLogs: ({ action = '', outcome = '', actorUsername = '', limit = 50, offset = 0 } = {}) => {
    const params = new URLSearchParams()
    if (action) params.set('action', action)
    if (outcome) params.set('outcome', outcome)
    if (actorUsername) params.set('actor_username', actorUsername)
    params.set('limit', String(limit))
    params.set('offset', String(offset))
    return apiRequest(`/api/admin/audit-logs?${params.toString()}`)
  },
}
