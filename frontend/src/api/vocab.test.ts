import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  deleteVocab,
  explainVocab,
  fillConfusables,
  fillPronunciations,
  getVocab,
  getVocabOverview,
  listVocab,
  updateVocab,
} from './vocab'

const fetchMock = vi.fn()

function jsonResponse(status: number, body: unknown): Response {
  return new Response(status === 204 ? null : JSON.stringify(body), {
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

describe('vocab api', () => {
  it('asks for the explanation of a word', async () => {
    fetchMock.mockResolvedValue(jsonResponse(200, { point: 'p' }))

    await explainVocab(5)

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/vocab/5/explanation')
    expect(init.method).toBe('POST')
  })

  it('asks for missing look-alike choices', async () => {
    fetchMock.mockResolvedValue(jsonResponse(200, { filled: 40, remaining: 2 }))

    expect(await fillConfusables()).toEqual({ filled: 40, remaining: 2 })
    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/vocab/confusables')
    expect(init.method).toBe('POST')
  })

  it('asks for missing pronunciations', async () => {
    fetchMock.mockResolvedValue(jsonResponse(200, { filled: 3, remaining: 0 }))

    expect(await fillPronunciations()).toEqual({ filled: 3, remaining: 0 })
    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/vocab/pronunciations')
    expect(init.method).toBe('POST')
  })

  it('listVocab sends the kind, level, scene and search filters', async () => {
    const body = { items: [], total: 0, page: 1, page_size: 50 }
    fetchMock.mockResolvedValue(jsonResponse(200, body))

    const result = await listVocab({
      kind: 'word',
      cefr: 'none',
      tagId: 3,
      query: 'air',
      added: 'today',
      page: 2,
    })

    expect(result).toEqual(body)
    const parsed = new URL(fetchMock.mock.calls[0][0])
    expect(parsed.pathname).toBe('/api/vocab')
    expect(Object.fromEntries(parsed.searchParams)).toEqual({
      kind: 'word',
      cefr: 'none',
      tag_id: '3',
      query: 'air',
      added: 'today',
      page: '2',
    })
  })

  it('getVocabOverview fetches the tile counts', async () => {
    fetchMock.mockResolvedValue(jsonResponse(200, { total: 0 }))

    await getVocabOverview()

    expect(new URL(fetchMock.mock.calls[0][0]).pathname).toBe('/api/vocab/overview')
  })

  it('getVocab fetches one item', async () => {
    fetchMock.mockResolvedValue(jsonResponse(200, { id: 5 }))

    expect(await getVocab(5)).toEqual({ id: 5 })
    expect(new URL(fetchMock.mock.calls[0][0]).pathname).toBe('/api/vocab/5')
  })

  it('updateVocab patches the level and scenes', async () => {
    fetchMock.mockResolvedValue(jsonResponse(200, { id: 5 }))

    await updateVocab(5, { cefr: null, tag_ids: [1] })

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/vocab/5')
    expect(init.method).toBe('PATCH')
    expect(JSON.parse(init.body)).toEqual({ cefr: null, tag_ids: [1] })
  })

  it('deleteVocab deletes one item', async () => {
    fetchMock.mockResolvedValue(jsonResponse(204, null))

    await deleteVocab(5)

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/vocab/5')
    expect(init.method).toBe('DELETE')
  })
})
