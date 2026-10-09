import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'
import { afterAll, afterEach, beforeAll, describe, expect, it } from 'vitest'
import { suggestExpressions } from '../api/ai'
import { handlers } from './handlers'

const server = setupServer(...handlers)

beforeAll(() => server.listen({ onUnhandledFrame: 'error' }))
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

describe('dev mock handlers', () => {
  it('returns fake AI suggestions that mention the input text', async () => {
    server.use(
      http.post('*/api/entries/duplicates', () => HttpResponse.json({ duplicate_candidates: [] })),
    )
    const result = await suggestExpressions('あいつマジむかつく')

    expect(result.expressions.length).toBeGreaterThanOrEqual(2)
    for (const e of result.expressions) {
      expect(e.english_text).toBeTruthy()
      expect(['casual', 'neutral', 'formal', 'slang']).toContain(e.formality)
      expect(e.example_sentence).toBeTruthy()
      expect(e.example_translation).toBeTruthy()
    }
    expect(result.expressions[0].nuance).toContain('あいつマジむかつく')
    expect(result.duplicate_candidates).toEqual([])
    expect(result.model).toBe('mock')
  })

  it('fills duplicate candidates from the real duplicates endpoint', async () => {
    const candidates = [{ entry_id: 5, japanese_text: '疲れた', similarity: 0.95 }]
    server.use(
      http.post('*/api/entries/duplicates', () =>
        HttpResponse.json({ duplicate_candidates: candidates }),
      ),
    )

    const result = await suggestExpressions('疲れたー')

    expect(result.duplicate_candidates).toEqual(candidates)
  })

  it('falls back to no duplicates when the duplicates lookup fails', async () => {
    server.use(http.post('*/api/entries/duplicates', () => HttpResponse.error()))

    const result = await suggestExpressions('疲れたー')

    expect(result.duplicate_candidates).toEqual([])
  })
})
