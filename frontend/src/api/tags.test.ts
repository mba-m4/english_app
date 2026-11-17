import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  addTagToEntries,
  createTag,
  deleteTag,
  listTags,
  removeTagFromEntries,
  updateTag,
} from './tags'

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

describe('tags api', () => {
  it('listTags GETs all tags', async () => {
    const tags = [{ id: 3, name: '感情', color: '#2F6E58' }]
    fetchMock.mockResolvedValue(jsonResponse(200, tags))

    await expect(listTags()).resolves.toEqual(tags)

    expect(new URL(fetchMock.mock.calls[0][0]).pathname).toBe('/api/tags')
  })

  it('createTag POSTs the name', async () => {
    const tag = { id: 4, name: '口語', color: '#2F6E58' }
    fetchMock.mockResolvedValue(jsonResponse(201, tag))

    await expect(createTag('口語')).resolves.toEqual(tag)

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/tags')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual({ name: '口語' })
  })

  it('updateTag PATCHes the given fields', async () => {
    fetchMock.mockResolvedValue(jsonResponse(200, { id: 3, name: '職場', color: '#2F6E58' }))

    await updateTag(3, { name: '職場' })

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/tags/3')
    expect(init.method).toBe('PATCH')
    expect(JSON.parse(init.body)).toEqual({ name: '職場' })
  })

  it('deleteTag DELETEs the tag', async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 204 }))

    await deleteTag(3)

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/tags/3')
    expect(init.method).toBe('DELETE')
  })

  it('addTagToEntries POSTs the entry ids and returns the counted tag', async () => {
    const tag = { id: 3, name: '仕事', color: '#2F6E58', entry_count: 2, vocab_count: 0 }
    fetchMock.mockResolvedValue(jsonResponse(200, tag))

    await expect(addTagToEntries(3, [1, 2])).resolves.toEqual(tag)

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/tags/3/entries')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual({ entry_ids: [1, 2] })
  })

  it('removeTagFromEntries POSTs the entry ids to the remove endpoint', async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(200, { id: 3, name: '仕事', color: '#2F6E58', entry_count: 0, vocab_count: 0 }),
    )

    await removeTagFromEntries(3, [1, 2])

    const [url, init] = fetchMock.mock.calls[0]
    expect(new URL(url).pathname).toBe('/api/tags/3/entries/remove')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body)).toEqual({ entry_ids: [1, 2] })
  })
})
