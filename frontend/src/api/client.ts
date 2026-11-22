// With no VITE_API_BASE_URL the app calls its own origin and the Vite dev server proxies
// /api to the backend, so it also works from a phone on the same Wi-Fi.
export function apiBaseUrl(configured: string | undefined, pageOrigin: string): string {
  return configured || pageOrigin
}

const API_BASE_URL: string = apiBaseUrl(import.meta.env.VITE_API_BASE_URL, window.location.origin)

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: Record<string, unknown>

  constructor(
    status: number,
    code: string,
    message: string,
    details: Record<string, unknown> = {},
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

type QueryValue = string | number | undefined | null

export function buildUrl(path: string, params: Record<string, QueryValue> = {}): string {
  const url = new URL(path, API_BASE_URL)
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== '') {
      url.searchParams.set(key, String(value))
    }
  }
  return url.toString()
}

export async function request<T>(url: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (init.body !== undefined) headers.set('Content-Type', 'application/json')

  const response = await fetch(url, { ...init, headers })

  if (!response.ok) {
    const body = await response.json().catch(() => null)
    const error = body?.error
    throw new ApiError(
      response.status,
      error?.code ?? `HTTP_${response.status}`,
      error?.message ?? response.statusText,
      error?.details ?? {},
    )
  }
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}
