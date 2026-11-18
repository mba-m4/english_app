import type { RecallState, StudyBoard } from '../types/study'

export function cardColumn(board: StudyBoard, vocabId: number): RecallState | undefined {
  return (Object.keys(board.columns) as RecallState[]).find((state) =>
    board.columns[state].some((c) => c.vocab_id === vocabId),
  )
}

/** The board with one card moved to the top of `to` (for showing a drop at once). */
export function withCardMoved(board: StudyBoard, vocabId: number, to: RecallState): StudyBoard {
  const from = cardColumn(board, vocabId)
  const card = from && board.columns[from].find((c) => c.vocab_id === vocabId)
  if (!from || !card || from === to) return board
  return {
    columns: {
      ...board.columns,
      [from]: board.columns[from].filter((c) => c.vocab_id !== vocabId),
      [to]: [card, ...board.columns[to]],
    },
  }
}
