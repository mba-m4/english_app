import { describe, expect, it } from 'vitest'
import type { BoardCard, StudyBoard } from '../types/study'
import { cardColumn, withCardMoved } from './board'

const card = (vocabId: number, headword: string): BoardCard => ({
  vocab_id: vocabId,
  kind: 'word',
  headword,
  cefr: 'A1',
  meanings: [],
  retention: null,
  due_date: null,
  last_studied: null,
  misses: 0,
  added_at: '2026-11-01T00:00:00',
})

const board: StudyBoard = {
  columns: {
    new: [card(1, 'hungry'), card(2, 'sleepy')],
    forgotten: [],
    learning: [card(3, 'tired')],
    remembered: [],
  },
}

describe('board', () => {
  it('finds the column a card is in', () => {
    expect(cardColumn(board, 3)).toBe('learning')
    expect(cardColumn(board, 99)).toBeUndefined()
  })

  it('moves a card to the top of another column without touching the original', () => {
    const moved = withCardMoved(board, 2, 'remembered')

    expect(moved.columns.new.map((c) => c.headword)).toEqual(['hungry'])
    expect(moved.columns.remembered.map((c) => c.headword)).toEqual(['sleepy'])
    expect(board.columns.new).toHaveLength(2)
  })

  it('leaves the board as it is for an unknown card', () => {
    expect(withCardMoved(board, 99, 'learning')).toBe(board)
  })
})
