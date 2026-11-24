import { describe, expect, it } from 'vitest'
import type { BoardCard, StudyBoard } from '../types/study'
import { BOARD_SORTS, sortBoard } from './boardSort'

function card(headword: string, extra: Partial<BoardCard> = {}): BoardCard {
  return {
    vocab_id: headword.length,
    kind: 'word',
    headword,
    cefr: null,
    meanings: [],
    retention: null,
    due_date: null,
    last_studied: null,
    misses: 0,
    added_at: '2026-11-01T00:00:00',
    ...extra,
  }
}

const words = [
  card('banana', {
    cefr: 'B1',
    last_studied: '2026-11-20',
    misses: 1,
    added_at: '2026-11-03T00:00:00',
  }),
  card('Apple', {
    cefr: 'A2',
    last_studied: '2026-11-24',
    misses: 4,
    added_at: '2026-11-01T00:00:00',
  }),
  card('cherry', { cefr: null, last_studied: null, misses: 0, added_at: '2026-11-05T00:00:00' }),
  card('date', {
    cefr: 'C1',
    last_studied: '2026-11-10',
    misses: 4,
    added_at: '2026-11-02T00:00:00',
  }),
]

const order = (sort: Parameters<typeof sortBoard>[1]) =>
  sortBoard(
    { columns: { new: words, forgotten: [], learning: [], remembered: [] } },
    sort,
  ).columns.new.map((c) => c.headword)

describe('sortBoard', () => {
  it('keeps the board order (weakest memory first) by default', () => {
    expect(order('recall')).toEqual(['banana', 'Apple', 'cherry', 'date'])
  })

  it('sorts by name both ways, ignoring capitals', () => {
    expect(order('name_asc')).toEqual(['Apple', 'banana', 'cherry', 'date'])
    expect(order('name_desc')).toEqual(['date', 'cherry', 'banana', 'Apple'])
  })

  it('sorts by level both ways, undetermined last', () => {
    expect(order('cefr_asc')).toEqual(['Apple', 'banana', 'date', 'cherry'])
    expect(order('cefr_desc')).toEqual(['date', 'banana', 'Apple', 'cherry'])
  })

  it('sorts by the last study day both ways, never studied last', () => {
    expect(order('studied_recent')).toEqual(['Apple', 'banana', 'date', 'cherry'])
    expect(order('studied_oldest')).toEqual(['date', 'banana', 'Apple', 'cherry'])
  })

  it('puts the most missed first, then by name', () => {
    expect(order('misses')).toEqual(['Apple', 'date', 'banana', 'cherry'])
  })

  it('puts the newest registered first', () => {
    expect(order('added_newest')).toEqual(['cherry', 'banana', 'date', 'Apple'])
  })

  it('offers nine orders with Japanese labels', () => {
    expect(BOARD_SORTS.map((s) => s.label)).toEqual([
      '記憶が薄れている順',
      '名前順（A→Z）',
      '名前順（Z→A）',
      '難易度（やさしい順）',
      '難易度（むずかしい順）',
      '最近学習した順',
      '学習が古い順',
      'よく間違える順',
      '登録が新しい順',
    ])
  })

  it('leaves the board as it is for the default order', () => {
    const board: StudyBoard = {
      columns: { new: words, forgotten: [], learning: [], remembered: [] },
    }
    expect(sortBoard(board, 'recall')).toBe(board)
  })
})
