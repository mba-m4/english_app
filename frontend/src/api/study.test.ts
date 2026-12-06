import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  moveBoardCard,
  getStudyBoard,
  getStudyOverview,
  getStudyStats,
  reviewStudyItem,
  startStudySession,
  explainStudyItem,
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

  it('getStudyOverview sends the slice of the word book', async () => {
    fetchMock.mockResolvedValue(jsonResponse({}))

    await getStudyOverview({ kind: 'idiom', cefr: 'B2', tagId: 3, added: 'week' })

    const params = Object.fromEntries(new URL(fetchMock.mock.calls[0][0]).searchParams)
    expect(params).toEqual({ kind: 'idiom', cefr: 'B2', tag_id: '3', added: 'week' })
  })

  it('startStudySession POSTs the filter', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ items: [] }))

    await startStudySession({ status: 'forgotten', limit: 10, quiz_type: 'en_to_ja' })

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/study/session')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual({ status: 'forgotten', limit: 10, quiz_type: 'en_to_ja' })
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

  it('asks the AI to explain an answered question', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ point: 'p' }))
    const question = {
      quiz_type: 'cloze' as const,
      prompt: "I'm _____.",
      hint: '疲れた',
      choices: ['exhausted', 'hungry'],
      selected_answer: 'hungry',
    }

    await explainStudyItem(901, question)

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/study/901/explanation')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual(question)
  })

  it('getStudyStats GETs the stats', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ total_reviews: 0 }))

    await expect(getStudyStats()).resolves.toEqual({ total_reviews: 0 })

    expect(new URL(fetchMock.mock.calls[0][0]).pathname).toBe('/api/study/stats')
  })

  it('getStudyBoard GETs the words of a slice by recall', async () => {
    const board = { columns: { new: [], forgotten: [], learning: [], remembered: [] } }
    fetchMock.mockResolvedValue(jsonResponse(board))

    await expect(getStudyBoard({ kind: 'word', cefr: 'none', tagId: 3 })).resolves.toEqual(board)

    const url = new URL(fetchMock.mock.calls[0][0])
    expect(url.pathname).toBe('/api/study/board')
    expect(Object.fromEntries(url.searchParams)).toEqual({
      kind: 'word',
      cefr: 'none',
      tag_id: '3',
    })
  })

  it('moveBoardCard PUTs the column the card was dropped on', async () => {
    fetchMock.mockResolvedValue(jsonResponse({ vocab_id: 5 }))

    await moveBoardCard(5, 'remembered')

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/study/board/5')
    expect(init.method).toBe('PUT')
    expect(JSON.parse(init.body)).toEqual({ state: 'remembered' })
  })
})
