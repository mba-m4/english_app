import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  getStudyBoard,
  getStudyOverview,
  getStudyStats,
  reviewStudyItem,
  startStudySession,
} from './study'

const fetchMock = vi.fn()

function jsonResponse(body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status: 200,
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

describe('study api', () => {
  it('getStudyOverview GETs the overview', async () => {
    const overview = { total: 1, due_count: 0, status_counts: { new: 1 } }
    fetchMock.mockResolvedValue(jsonResponse(overview))

    await expect(getStudyOverview()).resolves.toEqual(overview)

    expect(new URL(fetchMock.mock.calls[0][0]).pathname).toBe('/api/study/overview')
  })

  it('getStudyOverview sends tag_id when limited to a tag', async () => {
    fetchMock.mockResolvedValue(jsonResponse({}))

    await getStudyOverview(3)

    expect(new URL(fetchMock.mock.calls[0][0]).searchParams.get('tag_id')).toBe('3')
  })

  it('startStudySession POSTs the filter', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ items: [] }))

    await startStudySession({ status: 'weak', limit: 10, quiz_type: 'en_to_ja' })

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/study/session')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual({ status: 'weak', limit: 10, quiz_type: 'en_to_ja' })
  })

  it('reviewStudyItem POSTs the answer for the item', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ result: 'correct' }))

    await reviewStudyItem(901, {
      quiz_type: 'ja_to_en',
      selected_answer: "I'm tired.",
      response_time_ms: 2400,
    })

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/study/901/review')
    expect(JSON.parse(init.body)).toEqual({
      quiz_type: 'ja_to_en',
      selected_answer: "I'm tired.",
      response_time_ms: 2400,
    })
  })

  it('getStudyStats GETs the stats', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ total_reviews: 0 }))

    await expect(getStudyStats()).resolves.toEqual({ total_reviews: 0 })

    expect(new URL(fetchMock.mock.calls[0][0]).pathname).toBe('/api/study/stats')
  })

  it('getStudyBoard GETs the board with optional kind and tag', async () => {
    const board = { columns: { not_yet: [], learning: [], remembered: [] } }
    fetchMock.mockResolvedValue(jsonResponse(board))

    await expect(getStudyBoard({ type: 'word', tagId: 3 })).resolves.toEqual(board)

    const url = new URL(fetchMock.mock.calls[0][0])
    expect(url.pathname).toBe('/api/study/board')
    expect(url.searchParams.get('type')).toBe('word')
    expect(url.searchParams.get('tag_id')).toBe('3')
  })
})
