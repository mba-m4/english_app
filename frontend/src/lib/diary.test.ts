import { describe, expect, it } from 'vitest'
import { markPhrases } from './diary'

describe('markPhrases', () => {
  it('marks each phrase in order, the first match after the last one', () => {
    expect(markPhrases('I go to park. I go home.', ['go', 'park', 'go'])).toEqual([
      { text: 'I ', marked: false },
      { text: 'go', marked: true },
      { text: ' to ', marked: false },
      { text: 'park', marked: true },
      { text: '. I ', marked: false },
      { text: 'go', marked: true },
      { text: ' home.', marked: false },
    ])
  })

  it('matches whole words only, ignoring case', () => {
    expect(markPhrases('Going to go.', ['go'])).toEqual([
      { text: 'Going to ', marked: false },
      { text: 'go', marked: true },
      { text: '.', marked: false },
    ])
  })

  it('looks from the start again for a phrase written out of order, and skips missing ones', () => {
    expect(markPhrases('very relax day', ['day', 'relax', 'nothing', ''])).toEqual([
      { text: 'very ', marked: false },
      { text: 'relax', marked: true },
      { text: ' ', marked: false },
      { text: 'day', marked: true },
    ])
  })
})
