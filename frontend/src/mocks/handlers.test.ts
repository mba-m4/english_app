import { setupServer } from 'msw/node'
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { suggestExpressions } from '../api/ai'
import { handlers } from './handlers'

const server = setupServer(...handlers)

beforeAll(() => server.listen({ onUnhandledRequest: 'error' }))
afterAll(() => server.close())

describe('dev mock handlers', () => {
  it('returns fake AI suggestions that mention the input text', async () => {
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
})
