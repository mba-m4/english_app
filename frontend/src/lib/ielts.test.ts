import { describe, expect, it } from 'vitest'
import { formatClock, PARTS, wordCount } from './ielts'

describe('wordCount', () => {
  it('counts words as IELTS does', () => {
    expect(wordCount('')).toBe(0)
    expect(wordCount("  I don't think well-known rules from 2026 apply.  ")).toBe(8)
    expect(wordCount('One.\nTwo, three!')).toBe(3)
  })
})

describe('formatClock', () => {
  it('shows minutes and seconds, past zero too', () => {
    expect(formatClock(40 * 60)).toBe('40:00')
    expect(formatClock(65)).toBe('1:05')
    expect(formatClock(-75)).toBe('1:15')
  })
})

describe('PARTS', () => {
  it('knows the time and length of Writing Task 2', () => {
    expect(PARTS.writing_task2).toMatchObject({
      label: 'Writing Task 2',
      minutes: 40,
      minWords: 250,
    })
  })
})
