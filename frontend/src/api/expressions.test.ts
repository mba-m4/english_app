import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { deleteExpression, updateExpression } from './expressions'

const fetchMock = vi.fn()

beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  fetchMock.mockReset()
  vi.unstubAllGlobals()
})

describe('expressions api', () => {
  it('deleteExpression sends DELETE and handles 204 No Content', async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }))

    await expect(deleteExpression(101)).resolves.toBeUndefined()

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/expressions/101')
    expect(init.method).toBe('DELETE')
  })

  it('updateExpression sends only the changed fields with PATCH', async () => {
    const updated = {
      id: 101,
      english_text: "I'm exhausted.",
      formality: 'casual',
      nuance: null,
      source: 'ai',
      example_sentences: [],
    }
    fetchMock.mockResolvedValue(
      new Response(JSON.stringify(updated), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    )

    await expect(
      updateExpression(101, { english_text: "I'm exhausted.", nuance: null }),
    ).resolves.toEqual(updated)

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/expressions/101')
    expect(init.method).toBe('PATCH')
    expect(JSON.parse(init.body)).toEqual({ english_text: "I'm exhausted.", nuance: null })
  })
})
