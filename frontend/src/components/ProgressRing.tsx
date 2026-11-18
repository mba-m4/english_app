import { RECALL_LABELS, RECALL_STATES } from '../lib/recall'
import type { RecallCounts, RecallState } from '../types/study'

const SIZE = 48
const STROKE = 6
const RADIUS = (SIZE - STROKE) / 2
const CIRCUMFERENCE = 2 * Math.PI * RADIUS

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
  if (total === 0) return null
  const percent = Math.round((counts.remembered / total) * 100)
  const breakdown = RECALL_STATES.map((s) => `${RECALL_LABELS[s]} ${counts[s]}`).join('・')

  const drawn = DRAW_ORDER.filter((state) => counts[state] > 0)
  const lengths = drawn.map((state) => (counts[state] / total) * CIRCUMFERENCE)
  const arcs = drawn.map((state, i) => ({
    state,
    length: lengths[i],
    // Each arc starts where the ones before it end.
    offset: lengths.slice(0, i).reduce((sum, l) => sum + l, 0),
  }))

  return (
    <span
      role="img"
      aria-label={`覚えた ${percent}%（${breakdown}）`}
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
        {percent}%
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
