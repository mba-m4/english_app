import { describe, expect, it } from 'vitest'
import { isWholeBook, parseSlice, sliceQuery, sliceTitle } from './slice'

describe('slice', () => {
  it('reads and writes the registration period', () => {
    const slice = parseSlice(new URLSearchParams('added=today&kind=word'))

    expect(slice).toEqual({ kind: 'word', cefr: undefined, tagId: undefined, added: 'today' })
    expect(sliceQuery(slice)).toBe('kind=word&added=today')
    expect(isWholeBook(slice)).toBe(false)
  })

  it('ignores an unknown period', () => {
    expect(parseSlice(new URLSearchParams('added=year')).added).toBeUndefined()
  })

  it('titles the words registered today or in the last 7 days', () => {
    expect(sliceTitle({ added: 'today' })).toBe('今日登録した単語')
    expect(sliceTitle({ added: 'week' })).toBe('7日以内に登録した単語')
  })
})
