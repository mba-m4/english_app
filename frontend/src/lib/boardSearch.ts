import type { BoardCard, RecallState, StudyBoard } from '../types/study'

/**
 * Folds case, full-width letters and katakana → hiragana one character at a time, so an
 * index in the folded text is the same index in the original (for highlighting).
 */
function fold(text: string): string {
  return Array.from(text, (ch) => {
    const n = ch.normalize('NFKC').toLowerCase()
    const one = n.length === 1 ? n : ch.toLowerCase()
    const code = one.charCodeAt(0)
    // Katakana ァ..ヶ sit 0x60 above their hiragana.
    return code >= 0x30a1 && code <= 0x30f6 ? String.fromCharCode(code - 0x60) : one
  }).join('')
}

/**
 * How well a card matches a search, lower is better: 0 headword starts with it, 1 a later
 * word of the headword does, 2 it is somewhere in the headword, 3 it is in a meaning.
 * Null when it doesn't match.
 */
export function matchRank(card: BoardCard, query: string): number | null {
  const q = fold(query.trim())
  if (!q) return 0
  const head = fold(card.headword)
  if (head.startsWith(q)) return 0
  if (head.split(/[\s-]+/).some((word) => word.startsWith(q))) return 1
  if (head.includes(q)) return 2
  if (card.meanings.some((m) => fold(m).includes(q))) return 3
  return null
}

/** The board with only the cards that match, best match first in each column. */
export function filterBoard(board: StudyBoard, query: string): StudyBoard {
  if (!query.trim()) return board
  const columns = {} as Record<RecallState, BoardCard[]>
  for (const [state, cards] of Object.entries(board.columns) as [RecallState, BoardCard[]][]) {
    columns[state] = cards
      .map((card) => ({ card, rank: matchRank(card, query) }))
      .filter((m): m is { card: BoardCard; rank: number } => m.rank !== null)
      .sort((a, b) => a.rank - b.rank)
      .map((m) => m.card)
  }
  return { columns }
}

/** [start, end) of the first place the query appears in the text, or null. */
export function findMatch(text: string, query: string): [number, number] | null {
  const q = fold(query.trim())
  if (!q) return null
  const at = fold(text).indexOf(q)
  return at < 0 ? null : [at, at + q.length]
}
