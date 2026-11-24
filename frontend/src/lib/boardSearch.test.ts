import { describe, expect, it } from 'vitest'
import type { BoardCard, StudyBoard } from '../types/study'
import { filterBoard, findMatch, matchRank } from './boardSearch'

function card(vocab_id: number, headword: string, meanings: string[] = []): BoardCard {
  return {
    vocab_id,
    kind: 'word',
    headword,
    cefr: null,
    meanings,
    retention: null,
    due_date: null,
    last_studied: null,
    misses: 0,
    added_at: '2026-11-01T00:00:00',
  }
}

describe('matchRank', () => {
  it('ranks a headword that starts with the query first', () => {
    expect(matchRank(card(1, 'for'), 'f')).toBe(0)
    expect(matchRank(card(1, 'For'), 'f')).toBe(0)
  })

  it('then a later word of the headword that starts with it', () => {
    expect(matchRank(card(1, 'worn out'), 'out')).toBe(1)
  })

  it('then the query anywhere in the headword', () => {
    expect(matchRank(card(1, 'after'), 'f')).toBe(2)
  })

  it('then the query in a Japanese meaning, ignoring hiragana and katakana', () => {
    expect(matchRank(card(1, 'sleepy', ['眠い']), '眠')).toBe(3)
    expect(matchRank(card(1, 'starving', ['おなかがペコペコの']), 'ぺこ')).toBe(3)
  })

  it('reads full-width letters as half-width', () => {
    expect(matchRank(card(1, 'for'), 'ｆｏ')).toBe(0)
  })

  it('is null when nothing matches', () => {
    expect(matchRank(card(1, 'sleepy', ['眠い']), 'x')).toBeNull()
  })
})

describe('filterBoard', () => {
  const board: StudyBoard = {
    columns: {
      new: [card(1, 'after'), card(2, 'for'), card(3, 'sleepy', ['眠い'])],
      forgotten: [card(4, 'worn out')],
      learning: [card(5, 'freak')],
      remembered: [],
    },
  }

  it('keeps the matching cards of each column, best match first', () => {
    const result = filterBoard(board, 'f')
    expect(result.columns.new.map((c) => c.headword)).toEqual(['for', 'after'])
    expect(result.columns.forgotten).toEqual([])
    expect(result.columns.learning.map((c) => c.headword)).toEqual(['freak'])
  })

  it('returns the board unchanged for a blank query', () => {
    expect(filterBoard(board, '  ')).toBe(board)
  })
})

describe('findMatch', () => {
  it('finds where the query sits in a text, for highlighting', () => {
    expect(findMatch('worn out', 'OUT')).toEqual([5, 8])
    expect(findMatch('おなかがペコペコの', 'ぺこ')).toEqual([4, 6])
    expect(findMatch('sleepy', 'x')).toBeNull()
    expect(findMatch('sleepy', '')).toBeNull()
  })
})
