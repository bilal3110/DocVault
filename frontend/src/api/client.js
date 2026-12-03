const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')
const TOKEN_STORAGE_KEY = 'docvault_access_token'

let unauthorizedHandler = null

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = handler
}

export function getAuthToken() {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY)
  } catch {
    return null
  }
}

export function setAuthToken(token) {
  try {
    if (token) {
      localStorage.setItem(TOKEN_STORAGE_KEY, token)
    } else {
      localStorage.removeItem(TOKEN_STORAGE_KEY)
    }
  } catch {
    // Ignore storage failures in restricted contexts
  }
}

export class ApiError extends Error {
  constructor(message, { status = 500, code = 'API_ERROR' } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

async function parseErrorResponse(response) {
  let detail = `Request failed (${response.status}).`
  let code = 'API_ERROR'
  try {
    const data = await response.json()
    if (data && typeof data === 'object') {
      if (typeof data.detail === 'string') {
        detail = data.detail
      } else if (Array.isArray(data.detail) && data.detail.length > 0) {
        const first = data.detail[0]
        detail = first?.msg ? first.msg.replace(/^Value error,\s*/i, '') : detail
      } else if (typeof data.message === 'string') {
        detail = data.message
      }
      if (typeof data.code === 'string') {
        code = data.code
      }
    }
  } catch {
    // Response wasn't JSON
  }
  return new ApiError(detail, { status: response.status, code })
}

export async function apiRequest(path, options = {}) {
  const {
    method = 'GET',
    body,
    headers = {},
    auth = true,
    notifyOnUnauthorized = true,
  } = options

  const finalHeaders = { ...headers }
  let finalBody = body

  if (body && !(body instanceof FormData) && typeof body === 'object') {
    finalHeaders['Content-Type'] = 'application/json'
    finalBody = JSON.stringify(body)
  }

  if (auth) {
    const token = getAuthToken()
    if (token) {
      finalHeaders.Authorization = `Bearer ${token}`
    }
  }

  let response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers: finalHeaders,
      body: finalBody,
    })
  } catch {
    throw new ApiError('Unable to reach the DocVault server. Ensure the backend API is running.', {
      status: 0,
      code: 'NETWORK_ERROR',
    })
  }

  if (!response.ok) {
    const err = await parseErrorResponse(response)
    if (response.status === 401 && notifyOnUnauthorized && unauthorizedHandler) {
      unauthorizedHandler(err.message)
    }
    throw err
  }

  if (response.status === 204) {
    return null
  }
  const contentType = response.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    return response.json()
  }
  return response
}

function parseFilenameFromDisposition(disposition, fallbackName) {
  if (!disposition) return fallbackName
  const utf8Match = /filename\*=UTF-8''([^;]+)/i.exec(disposition)
  if (utf8Match?.[1]) {
    try {
      return decodeURIComponent(utf8Match[1].trim())
    } catch {
      // Fallback below
    }
  }
  const quotedMatch = /filename="([^"]+)"/i.exec(disposition)
  if (quotedMatch?.[1]) {
    return quotedMatch[1]
  }
  return fallbackName
}

export async function apiDownloadDocument(docId, fallbackName, password = null) {
  const token = getAuthToken()
  const headers = { 'Content-Type': 'application/json' }
  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  let response
  try {
    response = await fetch(`${API_BASE_URL}/api/documents/${docId}/download`, {
      method: 'POST',
      headers,
      body: JSON.stringify(password ? { password } : {}),
    })
  } catch {
    throw new ApiError('Unable to reach the DocVault server.', {
      status: 0,
      code: 'NETWORK_ERROR',
    })
  }

  if (!response.ok) {
    const err = await parseErrorResponse(response)
    if (response.status === 401 && unauthorizedHandler) {
      unauthorizedHandler(err.message)
    }
    throw err
  }

  const blob = await response.blob()
  const filename = parseFilenameFromDisposition(
    response.headers.get('content-disposition'),
    fallbackName || 'document',
  )
  return { blob, filename }
}
