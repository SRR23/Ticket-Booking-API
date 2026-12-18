/**
 * Thin fetch wrapper around the FastAPI backend.
 *
 * - Attaches the JWT access token to every authenticated request.
 * - On 401, refreshes the token pair once and retries the request.
 * - Turns error responses into ApiError with a readable message.
 */

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1'

const ACCESS_TOKEN_KEY = 'tickethub.accessToken'
const REFRESH_TOKEN_KEY = 'tickethub.refreshToken'

/** Fired when the session can't be refreshed, so the UI can log the user out. */
export const SESSION_EXPIRED_EVENT = 'tickethub:session-expired'

export const tokenStorage = {
  getAccessToken: () => localStorage.getItem(ACCESS_TOKEN_KEY),
  getRefreshToken: () => localStorage.getItem(REFRESH_TOKEN_KEY),
  save({ access_token, refresh_token }) {
    localStorage.setItem(ACCESS_TOKEN_KEY, access_token)
    localStorage.setItem(REFRESH_TOKEN_KEY, refresh_token)
  },
  clear() {
    localStorage.removeItem(ACCESS_TOKEN_KEY)
    localStorage.removeItem(REFRESH_TOKEN_KEY)
  },
}

export class ApiError extends Error {
  constructor(status, message, code) {
    super(message)
    this.status = status
    this.code = code
  }
}

/** FastAPI returns `detail` as a string (our errors) or a list (422 validation errors). */
function extractErrorMessage(payload, status) {
  const detail = payload?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail
      .map((issue) => {
        const field = issue.loc?.filter((part) => part !== 'body').join('.')
        return field ? `${field}: ${issue.msg}` : issue.msg
      })
      .join(' • ')
  }
  return status >= 500 ? 'Server error, please try again.' : `Request failed (${status})`
}

// Several requests may get 401 at the same time; share a single refresh call.
let refreshInFlight = null

async function refreshTokens() {
  const refreshToken = tokenStorage.getRefreshToken()
  if (!refreshToken) return false
  refreshInFlight ??= fetch(`${API_BASE_URL}/auth/refresh`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh_token: refreshToken }),
  })
    .then(async (response) => {
      if (!response.ok) return false
      tokenStorage.save(await response.json())
      return true
    })
    .catch(() => false)
    .finally(() => {
      refreshInFlight = null
    })
  return refreshInFlight
}

/**
 * @param {string} path      e.g. "/events"
 * @param {object} options   { method, body (JSON), form (URL-encoded), auth }
 */
export async function apiRequest(path, { method = 'GET', body, form, auth = true } = {}, isRetry = false) {
  const headers = {}
  let requestBody
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    requestBody = JSON.stringify(body)
  } else if (form !== undefined) {
    requestBody = new URLSearchParams(form)
  }
  const accessToken = tokenStorage.getAccessToken()
  if (auth && accessToken) headers.Authorization = `Bearer ${accessToken}`

  let response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, { method, headers, body: requestBody })
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Is the backend running on port 8000?', 'network_error')
  }

  if (response.status === 401 && auth && accessToken && !isRetry) {
    if (await refreshTokens()) return apiRequest(path, { method, body, form, auth }, true)
    tokenStorage.clear()
    window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT))
  }

  if (response.status === 204) return null
  const payload = await response.json().catch(() => null)
  if (!response.ok) {
    throw new ApiError(response.status, extractErrorMessage(payload, response.status), payload?.code)
  }
  return payload
}
