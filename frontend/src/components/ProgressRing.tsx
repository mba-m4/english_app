import { RECALL_LABELS, RECALL_STATES } from '../lib/recall'
import type { RecallCounts, RecallState } from '../types/study'

const SIZE = 48
const STROKE = 6
const RADIUS = (SIZE - STROKE) / 2
const CIRCUMFERENCE = 2 * Math.PI * RADIUS
// A state with any words keeps at least this much arc, so one moved card still shows.
const MIN_ARC = 4

function arcLengths(counts: RecallCounts, drawn: RecallState[], total: number): number[] {
  const lengths = drawn.map((s) => Math.max((counts[s] / total) * CIRCUMFERENCE, MIN_ARC))
  // Give the room the small arcs took back from the largest one.
  const excess = lengths.reduce((sum, l) => sum + l, 0) - CIRCUMFERENCE
  const largest = lengths.indexOf(Math.max(...lengths))
  return lengths.map((l, i) => (i === largest ? l - excess : l))
}

function percentLabel(remembered: number, total: number): string {
  const percent = Math.round((remembered / total) * 100)
  return remembered > 0 && percent === 0 ? '1%未満' : `${percent}%`
}

// Drawn clockwise from 12 o'clock: what is learned first, the untouched rest last.
const DRAW_ORDER: RecallState[] = ['remembered', 'learning', 'forgotten', 'new']
const STROKE_COLOR: Record<RecallState, string> = {
  new: 'var(--color-unstudied)',
  forgotten: 'var(--color-forgetting)',
  learning: 'var(--color-learning)',
  remembered: 'var(--color-remembered)',
}

/** How far a section of the word book is learned, like a chapter's progress. */
export function ProgressRing({ counts }: { counts: RecallCounts }) {
  const total = RECALL_STATES.reduce((sum, state) => sum + counts[state], 0)
  if (total === 0) {
    return (
      <span
        role="img"
        aria-label="未登録（まだ単語がありません）"
        className="relative inline-grid size-12 shrink-0 place-items-center"
      >
        <svg viewBox={`0 0 ${SIZE} ${SIZE}`} className="absolute inset-0" aria-hidden>
          <circle
            cx={SIZE / 2}
            cy={SIZE / 2}
            r={RADIUS}
            fill="none"
            stroke="var(--color-line)"
            strokeWidth={2}
            strokeDasharray="4 4"
          />
        </svg>
        <span aria-hidden className="text-[10px] text-muted">
          未登録
        </span>
      </span>
    )
  }
  const percent = percentLabel(counts.remembered, total)
  const breakdown = RECALL_STATES.map((s) => `${RECALL_LABELS[s]} ${counts[s]}`).join('・')

  const drawn = DRAW_ORDER.filter((state) => counts[state] > 0)
  const lengths = arcLengths(counts, drawn, total)
  const arcs = drawn.map((state, i) => ({
    state,
    length: lengths[i],
    // Each arc starts where the ones before it end.
    offset: lengths.slice(0, i).reduce((sum, l) => sum + l, 0),
  }))

  return (
    <span
      role="img"
      aria-label={`覚えた ${percent}（${breakdown}）`}
      className="relative inline-grid size-12 shrink-0 place-items-center"
    >
      <svg viewBox={`0 0 ${SIZE} ${SIZE}`} className="absolute inset-0 -rotate-90" aria-hidden>
        {arcs.map(({ state, length, offset: start }) => (
          <circle
            key={state}
            cx={SIZE / 2}
            cy={SIZE / 2}
            r={RADIUS}
            fill="none"
            stroke={STROKE_COLOR[state]}
            strokeWidth={STROKE}
            strokeDasharray={`${length} ${CIRCUMFERENCE - length}`}
            strokeDashoffset={-start}
          />
        ))}
      </svg>
      <span aria-hidden className="text-[11px] font-bold tabular-nums">
        {percent}
      </span>
    </span>
  )
}

/** One-line key for the ring colors, shown once above a tile grid. */
export function ProgressLegend() {
  return (
    <ul className="flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted">
      {RECALL_STATES.map((state) => (
        <li key={state} className="flex items-center gap-1">
          <span
            aria-hidden
            className="size-2.5 rounded-full"
            style={{ background: STROKE_COLOR[state] }}
          />
          {RECALL_LABELS[state]}
        </li>
      ))}
      <li>・中央の数字は「覚えた」の割合</li>
    </ul>
  )
}
