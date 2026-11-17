import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'
import { afterAll, afterEach, beforeAll, describe, expect, it } from 'vitest'
import { lookUpWord, suggestExpressions } from '../api/ai'
import { handlers } from './handlers'

const server = setupServer(...handlers)

beforeAll(() => server.listen({ onUnhandledFrame: 'error' }))
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

describe('dev mock handlers', () => {
  it('returns fake AI suggestions that mention the input text', async () => {
    server.use(
      http.post('*/api/entries/duplicates', () => HttpResponse.json({ duplicate_candidates: [] })),
      http.get('*/api/tags', () => HttpResponse.json([])),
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

  it('lists the words of each fake expression for the word book', async () => {
    server.use(
      http.post('*/api/entries/duplicates', () => HttpResponse.json({ duplicate_candidates: [] })),
      http.get('*/api/tags', () => HttpResponse.json([])),
    )

    const result = await suggestExpressions('あいつマジむかつく')

    for (const e of result.expressions) {
      expect(e.vocabulary.length).toBeGreaterThan(0)
      for (const v of e.vocabulary) {
        expect(e.english_text.toLowerCase()).toContain(v.surface.toLowerCase())
      }
    }
    expect(result.expressions.flatMap((e) => e.vocabulary).some((v) => v.kind === 'idiom')).toBe(
      true,
    )
  })

  it('picks a scene from the existing tags', async () => {
    server.use(
      http.post('*/api/entries/duplicates', () => HttpResponse.json({ duplicate_candidates: [] })),
      http.get('*/api/tags', () =>
        HttpResponse.json([
          { id: 7, name: '日常', color: '#2F6E58', entry_count: 0, vocab_count: 0 },
        ]),
      ),
    )

    const result = await suggestExpressions('疲れた')

    expect(result.suggested_tag_ids).toEqual([7])
    expect(result.scene_tags).toEqual(['日常'])
  })

  it('suggests no scene when there are no tags', async () => {
    server.use(
      http.post('*/api/entries/duplicates', () => HttpResponse.json({ duplicate_candidates: [] })),
      http.get('*/api/tags', () => HttpResponse.json([])),
    )

    expect((await suggestExpressions('疲れた')).suggested_tag_ids).toEqual([])
  })

  it('keeps Japanese input as the Japanese text', async () => {
    server.use(
      http.post('*/api/entries/duplicates', () => HttpResponse.json({ duplicate_candidates: [] })),
      http.get('*/api/tags', () => HttpResponse.json([])),
    )

    expect((await suggestExpressions('疲れた')).japanese_text).toBe('疲れた')
  })

  it('gives English input a mock Japanese translation and keeps it as an expression', async () => {
    server.use(
      http.post('*/api/entries/duplicates', () => HttpResponse.json({ duplicate_candidates: [] })),
      http.get('*/api/tags', () => HttpResponse.json([])),
    )

    const result = await suggestExpressions("I'm exhausted.")

    expect(result.japanese_text).toContain('モック')
    expect(result.expressions[0].english_text).toBe("I'm exhausted.")
    expect(result.expressions[0].vocabulary.map((v) => v.headword)).toContain('exhausted')
  })

  it('follows the input language chosen by hand', async () => {
    server.use(
      http.post('*/api/entries/duplicates', () => HttpResponse.json({ duplicate_candidates: [] })),
      http.get('*/api/tags', () => HttpResponse.json([])),
    )

    expect((await suggestExpressions('tsukareta', 'ja')).japanese_text).toBe('tsukareta')
    expect((await suggestExpressions('I went to 渋谷.', 'en')).japanese_text).toContain('モック')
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

  it('describes a looked-up word with meanings and example phrases', async () => {
    server.use(http.get('*/api/vocab', () => HttpResponse.json({ items: [], total: 0 })))

    const word = await lookUpWord('reservation')

    expect(word.headword).toBe('reservation')
    expect(word.meanings.length).toBeGreaterThan(0)
    expect(word.examples).toHaveLength(3)
    for (const e of word.examples) expect(e.english_sentence).toContain('reservation')
    expect(word.vocab_id).toBeNull()
  })
})
