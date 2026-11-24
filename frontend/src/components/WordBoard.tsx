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
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { getStudyBoard, moveBoardCard } from '../api/study'
import { cardColumn, withCardMoved } from '../lib/board'
import { filterBoard, findMatch } from '../lib/boardSearch'
import { BOARD_SORTS, sortBoard, type BoardSort } from '../lib/boardSort'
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

/** The text with the searched part marked. */
function Highlight({ text, query }: { text: string; query: string }) {
  const match = findMatch(text, query)
  if (!match) return <>{text}</>
  const [start, end] = match
  return (
    <>
      {text.slice(0, start)}
      <mark className="rounded-sm bg-accent-soft px-px text-accent-strong">
        {text.slice(start, end)}
      </mark>
      {text.slice(end)}
    </>
  )
}

function CardBody({
  card,
  column,
  query,
}: {
  card: BoardCard
  column: RecallState
  query: string
}) {
  const percent = card.retention === null ? null : Math.round(card.retention * 100)
  return (
    <>
      <span className="flex items-start gap-2">
        <span className="min-w-0 flex-1 font-serif text-base break-words sm:text-[17px]">
          <Highlight text={card.headword} query={query} />
        </span>
        <CefrBadge cefr={card.cefr} />
      </span>
      <span className="line-clamp-2 text-[13px] break-words text-muted sm:text-sm">
        {card.meanings.length > 0 ? (
          <Highlight text={card.meanings.join('・')} query={query} />
        ) : (
          '意味は未登録'
        )}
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

const CARD_CLASS = 'block h-full space-y-1.5 rounded-2xl border bg-white px-3 py-3'

function DraggableCard({
  card,
  column,
  query,
  wasDragged,
}: {
  card: BoardCard
  column: RecallState
  query: string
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
        className={`${CARD_CLASS} touch-manipulation border-line transition-colors hover:border-accent ${
          isDragging ? 'opacity-40' : ''
        }`}
      >
        <CardBody card={card} column={column} query={query} />
      </Link>
    </li>
  )
}

function Column({
  state,
  cards,
  selected,
  query,
  wasDragged,
}: {
  state: RecallState
  cards: BoardCard[]
  query: string
  /** The column the tabs show below PC width; PCs show every column. */
  selected: boolean
  wasDragged: () => boolean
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
          {query.trim() ? '一致する単語はありません' : `${RECALL_LABELS[state]}の単語はありません`}
        </p>
      ) : (
        <ul className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-1">
          {cards.slice(0, shown).map((card) => (
            <DraggableCard
              key={card.vocab_id}
              card={card}
              column={state}
              query={query}
              wasDragged={wasDragged}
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

/** Search field; "/" jumps to it from anywhere on the page, Esc clears it. */
function SearchBox({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const input = useRef<HTMLInputElement>(null)
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== '/' || e.metaKey || e.ctrlKey || e.altKey) return
      const target = e.target as HTMLElement | null
      if (target?.closest?.('input, textarea, select, [contenteditable="true"]')) return
      e.preventDefault()
      input.current?.focus()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])
  return (
    <div className="relative min-w-0 flex-1">
      <svg
        aria-hidden="true"
        viewBox="0 0 20 20"
        className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-muted"
      >
        <circle cx="8.5" cy="8.5" r="5.5" fill="none" stroke="currentColor" strokeWidth="1.8" />
        <path d="m13 13 4 4" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
      </svg>
      <input
        ref={input}
        type="search"
        aria-label="単語を検索"
        placeholder="単語・意味で検索"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => e.key === 'Escape' && onChange('')}
        // 16px text so iPhone Safari doesn't zoom in on focus; our own clear button replaces
        // the browser's.
        className="w-full rounded-full border border-line bg-white py-2.5 pr-11 pl-10 text-base placeholder:text-muted focus:border-accent focus:outline-none [&::-webkit-search-cancel-button]:appearance-none"
      />
      {value ? (
        <button
          type="button"
          aria-label="検索をクリア"
          onClick={() => {
            onChange('')
            input.current?.focus()
          }}
          className="absolute top-1/2 right-2 grid size-8 -translate-y-1/2 place-items-center rounded-full text-muted hover:bg-line-soft hover:text-ink"
        >
          <svg aria-hidden="true" viewBox="0 0 12 12" className="size-3">
            <path
              d="m2 2 8 8M10 2l-8 8"
              stroke="currentColor"
              strokeWidth="1.6"
              strokeLinecap="round"
            />
          </svg>
        </button>
      ) : (
        <kbd
          aria-hidden="true"
          className="pointer-events-none absolute top-1/2 right-3.5 hidden -translate-y-1/2 rounded border border-line px-1.5 text-xs text-muted lg:block"
        >
          /
        </kbd>
      )}
    </div>
  )
}

const SORT_KEY = 'board-sort'

/** The order picked last time on this device (browser storage may be unavailable). */
function savedSort(): BoardSort {
  try {
    const saved = localStorage.getItem(SORT_KEY)
    return BOARD_SORTS.some((s) => s.value === saved) ? (saved as BoardSort) : 'recall'
  } catch {
    return 'recall'
  }
}

function rememberSort(sort: BoardSort) {
  try {
    localStorage.setItem(SORT_KEY, sort)
  } catch {
    // Not remembered; the board still sorts.
  }
}

function SortPicker({ value, onChange }: { value: BoardSort; onChange: (v: BoardSort) => void }) {
  return (
    <span className="relative shrink-0">
      <select
        aria-label="並べ替え"
        value={value}
        onChange={(e) => onChange(e.target.value as BoardSort)}
        className="h-full max-w-[9.5rem] cursor-pointer appearance-none truncate rounded-full border border-line bg-white py-2.5 pr-8 pl-4 text-sm focus:border-accent focus:outline-none sm:max-w-none"
      >
        {BOARD_SORTS.map((s) => (
          <option key={s.value} value={s.value}>
            {s.label}
          </option>
        ))}
      </select>
      <svg
        aria-hidden="true"
        viewBox="0 0 12 12"
        className="pointer-events-none absolute top-1/2 right-3 size-3 -translate-y-1/2 text-muted"
      >
        <path
          d="M3 4.5h6M4 7h4M5 9.5h2"
          stroke="currentColor"
          strokeWidth="1.4"
          strokeLinecap="round"
        />
      </svg>
    </span>
  )
}

function headwordOf(board: StudyBoard | undefined, id: number | string): string {
  const all = board ? RECALL_STATES.flatMap((s) => board.columns[s]) : []
  return all.find((c) => c.vocab_id === Number(id))?.headword ?? '単語'
}

/**
 * Words of a slice by learning state. Phones and tablets pick one state with tabs and see its
 * cards two or three across; PCs show the four columns side by side. Drag a card to reschedule it
 * (the word page can too).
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
  const [query, setQuery] = useState('')
  const [sort, setSort] = useState<BoardSort>(savedSort)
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
    useSensor(TouchSensor, { activationConstraint: { delay: 150, tolerance: 8 } }),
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
  // Sorted first, so cards that match a search equally well keep the chosen order.
  const { columns } = filterBoard(sortBoard(data, sort), query)
  const active = activeId === null ? null : cardColumn(data, activeId)
  const firstWithWords = RECALL_STATES.find((s) => columns[s].length > 0)
  // Open the picked tab; until one is picked, or while a search empties it, the first state
  // that has words.
  const selected =
    (tab && (columns[tab].length > 0 || !query.trim()) ? tab : firstWithWords) ?? tab ?? 'new'
  const noHits = query.trim() !== '' && !firstWithWords

  return (
    <>
      <div aria-hidden="true" className="flex h-2.5 gap-0.5 overflow-hidden rounded-full">
        {RECALL_STATES.map((state) => (
          <span
            key={state}
            className={RECALL_BG[state]}
            style={{ flexGrow: data.columns[state].length }}
          />
        ))}
      </div>
      <p className="text-xs text-muted">
        <span className="lg:hidden">
          カードを少し長押しして上のタブに重ねると、学習状況を変えられます（単語のページでも変えられます）。
        </span>
        <span className="hidden lg:inline">
          カードを別の列へドラッグすると、学習状況を変えられます（単語のページでも変えられます）。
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
        <div className="sticky top-0 z-20 -mx-5 space-y-2 bg-white/95 px-5 py-2 backdrop-blur">
          <div className="flex gap-2 lg:max-w-2xl">
            <SearchBox value={query} onChange={setQuery} />
            <SortPicker
              value={sort}
              onChange={(next) => {
                setSort(next)
                rememberSort(next)
              }}
            />
          </div>
          <div
            role="tablist"
            aria-label="学習状況"
            className="grid grid-cols-4 gap-1 rounded-2xl bg-line-soft p-1 lg:hidden"
          >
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
        {noHits && (
          <p className="py-10 text-center text-sm text-muted">
            「{query.trim()}」に一致する単語はありません
          </p>
        )}
        <div className={`lg:grid lg:grid-cols-4 lg:items-start lg:gap-3 ${noHits ? 'hidden' : ''}`}>
          {RECALL_STATES.map((state) => (
            <Column
              key={state}
              state={state}
              cards={columns[state]}
              selected={state === selected}
              query={query}
              wasDragged={() => Date.now() - droppedAt.current < 300}
            />
          ))}
        </div>
        <DragOverlay>
          {active && activeId !== null && (
            <div className={`${CARD_CLASS} border-accent shadow-lg`}>
              <CardBody
                card={data.columns[active].find((c) => c.vocab_id === activeId)!}
                column={active}
                query={query}
              />
            </div>
          )}
        </DragOverlay>
      </DndContext>
    </>
  )
}
