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
  type UniqueIdentifier,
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

/** Cards shown per column before 「さらに表示」. */
const PAGE_SIZE = 20

/** Phone tabs are drop targets too: their ids are "tab:<state>". */
const TAB_PREFIX = 'tab:'

function stateOf(id: UniqueIdentifier): RecallState {
  return String(id).replace(TAB_PREFIX, '') as RecallState
}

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
        <span className="min-w-0 flex-1 font-serif text-base break-words sm:text-[17px]">
          {card.headword}
        </span>
        <CefrBadge cefr={card.cefr} />
      </span>
      <span className="line-clamp-2 text-[13px] break-words text-muted sm:text-sm">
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
            className="h-1 min-w-6 flex-1 overflow-hidden rounded-full bg-line-soft"
          >
            <span
              className={`block h-full ${RECALL_BG[column]}`}
              style={{ width: `${percent}%` }}
            />
          </span>
          {card.due_date && (
            <span className="text-[11px] whitespace-nowrap text-muted tabular-nums">
              次 {monthDay(card.due_date)}
            </span>
          )}
        </span>
      )}
    </>
  )
}

const CARD_BODY_CLASS = 'block space-y-1.5 px-3 pt-3 pb-2'

/** A native select, so a phone shows its own picker: moving without dragging. */
function StatePicker({
  card,
  column,
  onMove,
}: {
  card: BoardCard
  column: RecallState
  onMove: (to: RecallState) => void
}) {
  return (
    <span className="relative inline-flex items-center">
      <span
        aria-hidden="true"
        className={`pointer-events-none absolute left-2.5 size-2 rounded-full ${RECALL_BG[column]}`}
      />
      <select
        aria-label={`${card.headword}の学習状況`}
        value={column}
        onChange={(e) => onMove(e.target.value as RecallState)}
        className="cursor-pointer appearance-none rounded-full bg-line-soft py-1 pr-6 pl-6 text-xs text-ink hover:bg-line focus-visible:outline-2 focus-visible:outline-accent"
      >
        {RECALL_STATES.map((state) => (
          <option key={state} value={state}>
            {RECALL_LABELS[state]}
          </option>
        ))}
      </select>
      <svg
        aria-hidden="true"
        viewBox="0 0 12 12"
        className="pointer-events-none absolute right-2 size-2.5 text-muted"
      >
        <path d="M2.5 4.5 6 8l3.5-3.5" fill="none" stroke="currentColor" strokeWidth="1.5" />
      </svg>
    </span>
  )
}

function DraggableCard({
  card,
  column,
  wasDragged,
  onMove,
}: {
  card: BoardCard
  column: RecallState
  /** True right after a drag, so the drop doesn't also open the word. */
  wasDragged: () => boolean
  onMove: (to: RecallState) => void
}) {
  const { attributes, listeners, setNodeRef, isDragging } = useDraggable({ id: card.vocab_id })
  return (
    <li
      className={`flex flex-col rounded-2xl border border-line bg-white transition-colors hover:border-accent ${
        isDragging ? 'opacity-40' : ''
      }`}
    >
      <Link
        ref={setNodeRef}
        to={`/vocab/${card.vocab_id}`}
        onClick={(e) => wasDragged() && e.preventDefault()}
        {...attributes}
        {...listeners}
        // Still a link to the word (dnd-kit would make it a button).
        role={undefined}
        aria-roledescription="ドラッグできるカード"
        className={`${CARD_BODY_CLASS} flex-1 touch-manipulation rounded-t-2xl`}
      >
        <CardBody card={card} column={column} />
      </Link>
      <div className="px-3 pb-2.5">
        <StatePicker card={card} column={column} onMove={onMove} />
      </div>
    </li>
  )
}

function Column({
  state,
  cards,
  selected,
  wasDragged,
  onMove,
}: {
  state: RecallState
  cards: BoardCard[]
  /** The column the tabs show below PC width; PCs show every column. */
  selected: boolean
  wasDragged: () => boolean
  onMove: (vocabId: number, to: RecallState) => void
}) {
  const { setNodeRef, isOver } = useDroppable({ id: state })
  const [shown, setShown] = useState(PAGE_SIZE)
  const rest = cards.length - shown
  return (
    <section
      ref={setNodeRef}
      aria-label={RECALL_LABELS[state]}
      data-selected={selected}
      className={`${selected ? 'block' : 'hidden'} space-y-2.5 rounded-2xl transition-colors lg:block lg:p-3 ${
        isOver ? 'bg-accent-soft ring-2 ring-accent' : 'lg:bg-paper-dim'
      }`}
    >
      <h3 className="sr-only items-center gap-2 text-[15px] font-bold lg:not-sr-only lg:flex">
        <span aria-hidden="true" className={`size-2.5 rounded-full ${RECALL_BG[state]}`} />
        {RECALL_LABELS[state]}
        <span className="text-[13px] font-normal text-muted">{cards.length}件</span>
      </h3>
      {cards.length === 0 ? (
        <p className="rounded-2xl border border-dashed border-line px-3 py-6 text-center text-sm text-muted">
          {RECALL_LABELS[state]}の単語はありません
        </p>
      ) : (
        <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-1">
          {cards.slice(0, shown).map((card) => (
            <DraggableCard
              key={card.vocab_id}
              card={card}
              column={state}
              wasDragged={wasDragged}
              onMove={(to) => onMove(card.vocab_id, to)}
            />
          ))}
        </ul>
      )}
      {rest > 0 && (
        <button
          type="button"
          onClick={() => setShown((n) => n + PAGE_SIZE)}
          className="w-full rounded-full border border-line bg-white py-2 text-sm text-ink hover:border-accent hover:text-accent"
        >
          さらに表示（残り{rest}件）
        </button>
      )}
    </section>
  )
}

/** Phone tab for one column; dropping a card on it moves the card there. */
function StateTab({
  state,
  count,
  selected,
  onSelect,
}: {
  state: RecallState
  count: number
  selected: boolean
  onSelect: () => void
}) {
  const { setNodeRef, isOver } = useDroppable({ id: `${TAB_PREFIX}${state}` })
  return (
    <button
      ref={setNodeRef}
      type="button"
      role="tab"
      aria-label={`${RECALL_LABELS[state]} ${count}件`}
      aria-selected={selected}
      onClick={onSelect}
      className={`flex flex-col items-center gap-0.5 rounded-xl px-1 py-1.5 transition ${
        isOver
          ? 'scale-105 bg-accent-soft ring-2 ring-accent'
          : selected
            ? 'bg-white shadow-sm'
            : 'text-muted'
      }`}
    >
      <span className="flex items-center gap-1 text-[11px] whitespace-nowrap">
        <span aria-hidden="true" className={`size-2 rounded-full ${RECALL_BG[state]}`} />
        {RECALL_LABELS[state]}
      </span>
      <span className={`text-lg leading-none tabular-nums ${selected ? 'font-bold' : ''}`}>
        {count}
      </span>
    </button>
  )
}

function headwordOf(board: StudyBoard | undefined, id: number | string): string {
  const all = board ? RECALL_STATES.flatMap((s) => board.columns[s]) : []
  return all.find((c) => c.vocab_id === Number(id))?.headword ?? '単語'
}

/**
 * Words of a slice by learning state. Phones and tablets pick one state with tabs and see its
 * cards two or three across; PCs show the four columns side by side. Drag a card (or use its picker) to
 * reschedule it.
 */
export function WordBoard({ slice }: { slice: StudySlice }) {
  const queryClient = useQueryClient()
  const key = ['study-board', slice]
  const board = useQuery({
    queryKey: key,
    queryFn: () => getStudyBoard(slice),
    placeholderData: keepPreviousData,
  })
  const [activeId, setActiveId] = useState<number | null>(null)
  const [tab, setTab] = useState<RecallState | null>(null)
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
  // Touch waits for a long press so a swipe still scrolls the page.
  const sensors = useSensors(
    useSensor(MouseSensor, { activationConstraint: { distance: 6 } }),
    useSensor(TouchSensor, { activationConstraint: { delay: 250, tolerance: 8 } }),
    useSensor(KeyboardSensor),
  )

  const data = board.data
  const label = (id: UniqueIdentifier) => RECALL_LABELS[stateOf(id)]
  const announcements: Announcements = {
    onDragStart: ({ active }) => `${headwordOf(data, active.id)}を持ち上げました`,
    onDragOver: ({ active, over }) =>
      over
        ? `${headwordOf(data, active.id)}を「${label(over.id)}」の上に移動中`
        : `${headwordOf(data, active.id)}は列の外です`,
    onDragEnd: ({ active, over }) =>
      over
        ? `${headwordOf(data, active.id)}を「${label(over.id)}」に移しました`
        : `${headwordOf(data, active.id)}を元に戻しました`,
    onDragCancel: ({ active }) => `${headwordOf(data, active.id)}の移動をやめました`,
  }

  const moveCard = (vocabId: number, to: RecallState) => {
    if (!data || cardColumn(data, vocabId) === to) return
    queryClient.setQueryData<StudyBoard>(key, withCardMoved(data, vocabId, to))
    move.mutate({ vocabId, to })
  }

  const onDragEnd = ({ active, over }: DragEndEvent) => {
    setActiveId(null)
    droppedAt.current = Date.now()
    if (over) moveCard(Number(active.id), stateOf(over.id))
  }

  if (board.isError) return <ErrorAlert error={board.error} />
  if (!data) return <p className="text-muted">読み込み中…</p>
  const { columns } = data
  const active = activeId === null ? null : cardColumn(data, activeId)
  // Until a tab is picked, open the first state that has words.
  const selected = tab ?? RECALL_STATES.find((s) => columns[s].length > 0) ?? 'new'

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
        <span className="lg:hidden">
          カードを長押しして上のタブに重ねるか、カード下のボタンで学習状況を変えられます。
        </span>
        <span className="hidden lg:inline">
          カードを別の列へドラッグするか、カード下のボタンで学習状況を変えられます。
        </span>
      </p>
      {move.isError && <ErrorAlert error={move.error} />}
      <DndContext
        sensors={sensors}
        // Only scroll up and down, and slowly, so a card doesn't fly past its target.
        autoScroll={{ threshold: { x: 0, y: 0.12 }, acceleration: 3 }}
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
        <div
          role="tablist"
          aria-label="学習状況"
          className="sticky top-0 z-20 -mx-5 grid grid-cols-4 gap-1 bg-white/95 px-5 py-2 backdrop-blur lg:hidden"
        >
          <div className="col-span-4 grid grid-cols-4 gap-1 rounded-2xl bg-line-soft p-1">
            {RECALL_STATES.map((state) => (
              <StateTab
                key={state}
                state={state}
                count={columns[state].length}
                selected={state === selected}
                onSelect={() => setTab(state)}
              />
            ))}
          </div>
        </div>
        <div className="lg:grid lg:grid-cols-4 lg:items-start lg:gap-3">
          {RECALL_STATES.map((state) => (
            <Column
              key={state}
              state={state}
              cards={columns[state]}
              selected={state === selected}
              wasDragged={() => Date.now() - droppedAt.current < 300}
              onMove={moveCard}
            />
          ))}
        </div>
        <DragOverlay>
          {active && activeId !== null && (
            <div
              className={`${CARD_BODY_CLASS} rounded-2xl border border-accent bg-white pb-3 shadow-lg`}
            >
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
