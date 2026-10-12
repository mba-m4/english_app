import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from './client'
import {
  addExpressions,
  createEntry,
  deleteEntry,
  findDuplicates,
  getEntry,
  listEntries,
  updateEntry,
} from './entries'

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

  it('listEntries sends sort, added and type filters', async () => {
    fetchMock.mockResolvedValue(jsonResponse(200, { items: [], total: 0, page: 1, page_size: 20 }))

    await listEntries({ sort: 'oldest', added: 'today', type: 'word' })

    const params = new URL(fetchMock.mock.calls[0][0]).searchParams
    expect(params.get('sort')).toBe('oldest')
    expect(params.get('added')).toBe('today')
    expect(params.get('type')).toBe('word')
  })

  it('listEntries sends tag_id when filtering by tag', async () => {
    fetchMock.mockResolvedValue(jsonResponse(200, { items: [], total: 0, page: 1, page_size: 20 }))

    await listEntries({ tagId: 3 })

    expect(new URL(fetchMock.mock.calls[0][0]).searchParams.get('tag_id')).toBe('3')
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

  it('findDuplicates POSTs the japanese text and unwraps the candidates', async () => {
    const candidates = [{ entry_id: 5, japanese_text: '疲れた', similarity: 0.95 }]
    fetchMock.mockResolvedValue(jsonResponse(200, { duplicate_candidates: candidates }))

    await expect(findDuplicates('疲れたー')).resolves.toEqual(candidates)

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/entries/duplicates')
    expect(JSON.parse(init.body)).toEqual({ japanese_text: '疲れたー' })
  })

  it('addExpressions POSTs expressions to the entry', async () => {
    fetchMock.mockResolvedValue(jsonResponse(201, { id: 5 }))
    const expressions = [
      { english_text: "I'm beat.", formality: 'slang' as const, source: 'manual' as const },
    ]

    await addExpressions(5, expressions)

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/entries/5/expressions')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual({ expressions })
  })

  it('updateEntry PATCHes only the given fields', async () => {
    fetchMock.mockResolvedValue(jsonResponse(200, { id: 42, japanese_text: 'ムカつく' }))

    await expect(updateEntry(42, { japanese_text: 'ムカつく', note: null })).resolves.toEqual({
      id: 42,
      japanese_text: 'ムカつく',
    })

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/entries/42')
    expect(init.method).toBe('PATCH')
    expect(JSON.parse(init.body)).toEqual({ japanese_text: 'ムカつく', note: null })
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
