import {
  DndContext,
  DragOverlay,
  KeyboardSensor,
  MouseSensor,
  TouchSensor,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
  type Announcements,
  type DragEndEvent,
} from '@dnd-kit/core'
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import { Link } from 'react-router'
import { getStudyBoard, moveBoardCard } from '../api/study'
import { cardColumn, withCardMoved } from '../lib/board'
import { RECALL_BG, RECALL_LABELS, RECALL_STATES } from '../lib/recall'
import type { BoardCard, RecallState, StudyBoard, StudySlice } from '../types/study'
import { CefrBadge } from './CefrBadge'
import { ErrorAlert } from './TileGrid'

/** "2026-11-09" → "11/9" */
function monthDay(isoDate: string): string {
  const [, month, day] = isoDate.split('-').map(Number)
  return `${month}/${day}`
}

function CardBody({ card, column }: { card: BoardCard; column: RecallState }) {
  const percent = card.retention === null ? null : Math.round(card.retention * 100)
  return (
    <>
      <span className="flex items-start gap-2">
        <span className="min-w-0 flex-1 font-serif text-[17px] break-words">{card.headword}</span>
        <CefrBadge cefr={card.cefr} />
      </span>
      <span className="block text-sm break-words text-muted">
        {card.meanings.length > 0 ? card.meanings.join('・') : '意味は未登録'}
      </span>
      {percent !== null && (
        <span className="flex items-center gap-2">
          <span
            role="meter"
            aria-label={`記憶 ${percent}%`}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={percent}
            className="h-1 flex-1 overflow-hidden rounded-full bg-line-soft"
          >
            <span
              className={`block h-full ${RECALL_BG[column]}`}
              style={{ width: `${percent}%` }}
            />
          </span>
          {card.due_date && (
            <span className="text-[11px] text-muted tabular-nums">
              次の復習 {monthDay(card.due_date)}
            </span>
          )}
        </span>
      )}
    </>
  )
}

const CARD_CLASS = 'block space-y-1.5 rounded-2xl border border-line bg-white px-3.5 py-3'

function DraggableCard({
  card,
  column,
  wasDragged,
}: {
  card: BoardCard
  column: RecallState
  /** True right after a drag, so the drop doesn't also open the word. */
  wasDragged: () => boolean
}) {
  const { attributes, listeners, setNodeRef, isDragging } = useDraggable({ id: card.vocab_id })
  return (
    <li>
      <Link
        ref={setNodeRef}
        to={`/vocab/${card.vocab_id}`}
        onClick={(e) => wasDragged() && e.preventDefault()}
        {...attributes}
        {...listeners}
        // Still a link to the word (dnd-kit would make it a button).
        role={undefined}
        aria-roledescription="ドラッグできるカード"
        className={`${CARD_CLASS} touch-manipulation hover:border-accent ${isDragging ? 'opacity-40' : ''}`}
      >
        <CardBody card={card} column={column} />
      </Link>
    </li>
  )
}

function Column({
  state,
  cards,
  wasDragged,
}: {
  state: RecallState
  cards: BoardCard[]
  wasDragged: () => boolean
}) {
  const { setNodeRef, isOver } = useDroppable({ id: state })
  return (
    <section
      ref={setNodeRef}
      aria-label={RECALL_LABELS[state]}
      className={`w-[78%] shrink-0 snap-start space-y-2.5 rounded-2xl p-3 transition-colors md:w-auto ${
        isOver ? 'bg-accent-soft ring-2 ring-accent' : 'bg-paper-dim'
      }`}
    >
      <h3 className="flex items-center gap-2 text-[15px] font-bold">
        <span aria-hidden="true" className={`size-2.5 rounded-full ${RECALL_BG[state]}`} />
        {RECALL_LABELS[state]}
        <span className="text-[13px] font-normal text-muted">{cards.length}件</span>
      </h3>
      <ul className="min-h-16 space-y-2">
        {cards.map((card) => (
          <DraggableCard key={card.vocab_id} card={card} column={state} wasDragged={wasDragged} />
        ))}
      </ul>
    </section>
  )
}

function headwordOf(board: StudyBoard | undefined, id: number | string): string {
  const all = board ? RECALL_STATES.flatMap((s) => board.columns[s]) : []
  return all.find((c) => c.vocab_id === Number(id))?.headword ?? '単語'
}

/** Words of a slice in four columns by learning state; drag a card to reschedule it. */
export function WordBoard({ slice }: { slice: StudySlice }) {
  const queryClient = useQueryClient()
  const key = ['study-board', slice]
  const board = useQuery({
    queryKey: key,
    queryFn: () => getStudyBoard(slice),
    placeholderData: keepPreviousData,
  })
  const [activeId, setActiveId] = useState<number | null>(null)
  const droppedAt = useRef(0)
  const move = useMutation({
    mutationFn: ({ vocabId, to }: { vocabId: number; to: RecallState }) =>
      moveBoardCard(vocabId, to),
    onSettled: () =>
      Promise.all(
        ['study-board', 'study-progress', 'study-overview', 'vocab-item'].map((k) =>
          queryClient.invalidateQueries({ queryKey: [k] }),
        ),
      ),
  })
  // Touch waits for a long press so a swipe still scrolls the columns sideways.
  const sensors = useSensors(
    useSensor(MouseSensor, { activationConstraint: { distance: 6 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 250, tolerance: 8 } }),
    useSensor(KeyboardSensor),
  )

  const data = board.data
  const announcements: Announcements = {
    onDragStart: ({ active }) => `${headwordOf(data, active.id)}を持ち上げました`,
    onDragOver: ({ active, over }) =>
      over
        ? `${headwordOf(data, active.id)}を「${RECALL_LABELS[over.id as RecallState]}」の上に移動中`
        : `${headwordOf(data, active.id)}は列の外です`,
    onDragEnd: ({ active, over }) =>
      over
        ? `${headwordOf(data, active.id)}を「${RECALL_LABELS[over.id as RecallState]}」に移しました`
        : `${headwordOf(data, active.id)}を元に戻しました`,
    onDragCancel: ({ active }) => `${headwordOf(data, active.id)}の移動をやめました`,
  }

  const onDragEnd = ({ active, over }: DragEndEvent) => {
    setActiveId(null)
    droppedAt.current = Date.now()
    if (!data || !over) return
    const vocabId = Number(active.id)
    const to = over.id as RecallState
    if (cardColumn(data, vocabId) === to) return
    queryClient.setQueryData<StudyBoard>(key, withCardMoved(data, vocabId, to))
    move.mutate({ vocabId, to })
  }

  if (board.isError) return <ErrorAlert error={board.error} />
  if (!data) return <p className="text-muted">読み込み中…</p>
  const { columns } = data
  const active = activeId === null ? null : cardColumn(data, activeId)

  return (
    <>
      <div aria-hidden="true" className="flex h-2.5 gap-0.5 overflow-hidden rounded-full">
        {RECALL_STATES.map((state) => (
          <span
            key={state}
            className={RECALL_BG[state]}
            style={{ flexGrow: columns[state].length }}
          />
        ))}
      </div>
      <p className="text-xs text-muted">
        カードを別の列へドラッグすると、その単語の復習予定が変わります（スマホは長押し）。
      </p>
      {move.isError && <ErrorAlert error={move.error} />}
      <DndContext
        sensors={sensors}
        accessibility={{
          announcements,
          screenReaderInstructions: {
            draggable:
              'スペースキーで持ち上げ、矢印キーで列を移り、もう一度スペースキーで置きます。Escでやめます。',
          },
        }}
        onDragStart={({ active: a }) => setActiveId(Number(a.id))}
        onDragCancel={() => setActiveId(null)}
        onDragEnd={onDragEnd}
      >
        {/* On a phone the columns scroll sideways with the next one peeking in. */}
        <div className="-mx-5 flex snap-x snap-mandatory gap-3 overflow-x-auto px-5 pb-2 md:mx-0 md:grid md:grid-cols-4 md:overflow-visible md:px-0">
          {RECALL_STATES.map((state) => (
            <Column
              key={state}
              state={state}
              cards={columns[state]}
              wasDragged={() => Date.now() - droppedAt.current < 300}
            />
          ))}
        </div>
        <DragOverlay>
          {active && activeId !== null && (
            <div className={`${CARD_CLASS} rotate-2 shadow-lg`}>
              <CardBody
                card={columns[active].find((c) => c.vocab_id === activeId)!}
                column={active}
              />
            </div>
          )}
        </DragOverlay>
      </DndContext>
    </>
  )
}
