import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { deleteExpression } from './expressions'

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
})
