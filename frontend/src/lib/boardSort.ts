import type { BoardCard, RecallState, StudyBoard } from '../types/study'
import { CEFR_LEVELS } from '../types/vocab'

export type BoardSort =
  | 'recall'
  | 'name_asc'
  | 'name_desc'
  | 'cefr_asc'
  | 'cefr_desc'
  | 'studied_recent'
  | 'studied_oldest'
  | 'misses'
  | 'added_newest'

export const BOARD_SORTS: { value: BoardSort; label: string }[] = [
  { value: 'recall', label: '記憶が薄れている順' },
  { value: 'name_asc', label: '名前順（A→Z）' },
  { value: 'name_desc', label: '名前順（Z→A）' },
  { value: 'cefr_asc', label: '難易度（やさしい順）' },
  { value: 'cefr_desc', label: '難易度（むずかしい順）' },
  { value: 'studied_recent', label: '最近学習した順' },
  { value: 'studied_oldest', label: '学習が古い順' },
  { value: 'misses', label: 'よく間違える順' },
  { value: 'added_newest', label: '登録が新しい順' },
]

type Compare = (a: BoardCard, b: BoardCard) => number

const byName: Compare = (a, b) =>
  a.headword.localeCompare(b.headword, 'en', { sensitivity: 'base' })

/** Orders by a key where a card without one (null) always goes last. */
function nullsLast<T>(key: (c: BoardCard) => T | null, compare: (x: T, y: T) => number): Compare {
  return (a, b) => {
    const x = key(a)
    const y = key(b)
    if (x === null || y === null) return x === y ? 0 : x === null ? 1 : -1
    return compare(x, y)
  }
}

const level = (c: BoardCard) => (c.cefr ? CEFR_LEVELS.indexOf(c.cefr) : null)
const ascending = (x: number | string, y: number | string) => (x < y ? -1 : x > y ? 1 : 0)
const descending = (x: number | string, y: number | string) => ascending(y, x)

const COMPARE: Record<Exclude<BoardSort, 'recall'>, Compare> = {
  name_asc: byName,
  name_desc: (a, b) => byName(b, a),
  cefr_asc: nullsLast(level, ascending),
  cefr_desc: nullsLast(level, descending),
  studied_recent: nullsLast((c) => c.last_studied, descending),
  studied_oldest: nullsLast((c) => c.last_studied, ascending),
  misses: (a, b) => b.misses - a.misses || byName(a, b),
  added_newest: (a, b) => descending(a.added_at, b.added_at),
}

/** The board with each column in the chosen order; 'recall' is the server's own order. */
export function sortBoard(board: StudyBoard, sort: BoardSort): StudyBoard {
  if (sort === 'recall') return board
  const compare = COMPARE[sort]
  const columns = {} as Record<RecallState, BoardCard[]>
  for (const [state, cards] of Object.entries(board.columns) as [RecallState, BoardCard[]][]) {
    columns[state] = [...cards].sort(compare)
  }
  return { columns }
}
