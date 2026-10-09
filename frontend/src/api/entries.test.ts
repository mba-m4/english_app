import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from './client'
import { createEntry, deleteEntry, getEntry, listEntries } from './entries'

const fetchMock = vi.fn()

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  fetchMock.mockReset()
  vi.unstubAllGlobals()
})

describe('entries api', () => {
  it('listEntries sends query params and returns the parsed body', async () => {
    const body = { items: [], total: 0, page: 2, page_size: 20 }
    fetchMock.mockResolvedValue(jsonResponse(200, body))

    const result = await listEntries({ query: 'むかつく', page: 2 })

    expect(result).toEqual(body)
    const [url] = fetchMock.mock.calls[0]
    const parsed = new URL(url)
    expect(parsed.pathname).toBe('/api/entries')
    expect(parsed.searchParams.get('query')).toBe('むかつく')
    expect(parsed.searchParams.get('page')).toBe('2')
  })

  it('listEntries omits an empty query', async () => {
    fetchMock.mockResolvedValue(jsonResponse(200, { items: [], total: 0, page: 1, page_size: 20 }))

    await listEntries({ query: '' })

    const [url] = fetchMock.mock.calls[0]
    expect(new URL(url).searchParams.has('query')).toBe(false)
  })

  it('getEntry fetches a single entry by id', async () => {
    fetchMock.mockResolvedValue(jsonResponse(200, { id: 42 }))

    const result = await getEntry(42)

    expect(result).toEqual({ id: 42 })
    const [url] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/entries/42')
  })

  it('createEntry POSTs JSON', async () => {
    fetchMock.mockResolvedValue(jsonResponse(201, { id: 1 }))

    await createEntry({ type: 'word', japanese_text: 'むかつく' })

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/entries')
    expect(init.method).toBe('POST')
    expect(new Headers(init.headers).get('Content-Type')).toBe('application/json')
    expect(JSON.parse(init.body)).toEqual({ type: 'word', japanese_text: 'むかつく' })
  })

  it('deleteEntry handles 204 No Content', async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }))

    await expect(deleteEntry(42)).resolves.toBeUndefined()

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/entries/42')
    expect(init.method).toBe('DELETE')
  })

  it('throws ApiError carrying the unified error code', async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(404, {
        error: { code: 'ENTRY_NOT_FOUND', message: '指定されたentryが見つかりません', details: {} },
      }),
    )

    const error = await deleteEntry(999).catch((e: unknown) => e)

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({
      status: 404,
      code: 'ENTRY_NOT_FOUND',
      message: '指定されたentryが見つかりません',
    })
  })
})
