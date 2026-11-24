import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { updateSettings } from '../../api/settings'
import type { SettingsUpdate } from '../../types/settings'
import type { QuizType, RecallState, SessionRequest, StudyOverview } from '../../types/study'
import { canListen, canSpeak } from '../../lib/speech'
import { RECALL_LABELS, RECALL_STATES } from '../../lib/recall'
import { unlockSpeech } from '../../lib/speech'

const SESSION_SIZES = [10, 20, 30, 50] as const
const TIME_LIMITS = [null, 3, 5, 7, 10] as const

/** Saves a study option at once and refreshes what depends on it. */
function useSaveStudyOption() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (data: SettingsUpdate) => updateSettings(data),
    onSettled: () =>
      Promise.all(
        [['study-overview'], ['settings']].map((queryKey) =>
          queryClient.invalidateQueries({ queryKey }),
        ),
      ),
  })
}

/** A row of chips that picks one value and saves it straight away. */
function ChipGroup<T extends number | null>({
  label,
  options,
  value,
  format,
  onPick,
}: {
  label: string
  options: readonly T[]
  value: T
  format: (v: T) => string
  onPick: (v: T) => void
}) {
  return (
    <div className="space-y-1.5">
      <p id={`chips-${label}`} className="text-sm text-muted">
        {label}
      </p>
      <div role="radiogroup" aria-labelledby={`chips-${label}`} className="flex flex-wrap gap-2">
        {options.map((option) => (
          <label
            key={String(option)}
            className="cursor-pointer rounded-full border border-line px-3.5 py-1.5 text-sm tabular-nums has-checked:border-ink has-checked:bg-ink has-checked:font-bold has-checked:text-white has-focus-visible:outline-2 has-focus-visible:outline-accent"
          >
            <input
              type="radio"
              name={label}
              checked={option === value}
              onChange={() => onPick(option)}
              className="sr-only"
            />
            {format(option)}
          </label>
        ))}
      </div>
    </div>
  )
}

/** The daily goal, changed in place next to the goal ring. */
function GoalEditor({ goal, onSave }: { goal: number; onSave: (goal: number) => void }) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(String(goal))
  const value = Number(draft)
  const valid = Number.isInteger(value) && value >= 1 && value <= 1000
  if (!editing) {
    return (
      <button
        type="button"
        onClick={() => {
          setDraft(String(goal))
          setEditing(true)
        }}
        className="text-sm text-accent hover:underline"
      >
        目標を変える
      </button>
    )
  }
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        if (!valid) return
        onSave(value)
        setEditing(false)
      }}
      className="flex items-center gap-2"
    >
      <input
        type="number"
        aria-label="1日の目標（問）"
        min={1}
        max={1000}
        inputMode="numeric"
        autoFocus
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        className="w-20 rounded-lg border border-line px-2 py-1 text-base focus:border-accent focus:outline-none"
      />
      <span className="text-sm text-muted">問</span>
      <button
        type="submit"
        disabled={!valid}
        className="rounded-full bg-accent px-3 py-1 text-sm font-bold text-white disabled:opacity-40"
      >
        保存
      </button>
      <button type="button" onClick={() => setEditing(false)} className="text-sm text-muted">
        やめる
      </button>
    </form>
  )
}

interface StudyHomeProps {
  overview: StudyOverview
  starting: boolean
  /** listening: play the English of an en_to_ja quiz instead of showing it. */
  onStart: (request: SessionRequest, listening: boolean) => void
}

export function StudyHome({ overview, starting, onStart }: StudyHomeProps) {
  const [status, setStatus] = useState<RecallState | 'all'>('all')
  const [quizType, setQuizType] = useState<QuizType | 'listening'>('ja_to_en')
  const save = useSaveStudyOption()

  const ranges: { value: RecallState | 'all'; label: string; count: number }[] = [
    { value: 'all', label: 'すべて', count: overview.total },
    ...RECALL_STATES.map((s) => ({
      value: s,
      label: RECALL_LABELS[s],
      count: overview.status_counts[s],
    })),
  ]

  const { reviews_today, daily_goal } = overview
  const progress = Math.min(reviews_today, daily_goal)

  const modes = [
    ['ja_to_en', '日本語 → 英語', '日本語を見て、4つの英語から選びます'],
    ['en_to_ja', '英語 → 日本語', '英語を見て、4つの日本語から選びます'],
    ['ja_to_en_input', '日本語 → 英語（入力）', '英語をタイプして答えます'],
    ['flashcard', 'フラッシュカード（自己採点）', 'カードをめくって、覚えていたか自分で答えます'],
    ['cloze', '穴埋め（フレーズ）', '調べたフレーズの空欄に入る単語を選びます'],
    ...(canListen()
      ? [['speaking', '発話（英語で話す）', 'マイクに向かって英語で答えます'] as const]
      : []),
    ...(canSpeak()
      ? [
          [
            'listening',
            '聞き取り（英語音声 → 日本語）',
            '英語の音声を聞いて意味を選びます',
          ] as const,
        ]
      : []),
  ] as const
  const modeHint = modes.find(([value]) => value === quizType)?.[2]
  const left = Math.max(daily_goal - reviews_today, 0)

  return (
    <div className="space-y-6">
      <section className="flex items-center gap-5">
        <div
          role="progressbar"
          aria-label="今日の目標"
          aria-valuemin={0}
          aria-valuemax={daily_goal}
          aria-valuenow={progress}
          className="flex size-23 shrink-0 items-center justify-center rounded-full"
          style={{
            background: `conic-gradient(var(--color-accent) 0 ${(progress / daily_goal) * 100}%, var(--color-line-soft) 0 100%)`,
          }}
        >
          <div className="flex size-18 flex-col items-center justify-center rounded-full bg-white">
            <span className="text-2xl leading-none font-bold tabular-nums">{reviews_today}</span>
            <span className="text-[11px] text-muted">/ {daily_goal}問</span>
          </div>
        </div>
        <div className="space-y-1">
          <p className="text-[15px] font-bold">
            {left === 0 ? '目標達成！' : `今日の目標まであと${left}問`}
          </p>
          <p className="flex flex-wrap gap-x-3 text-sm text-muted tabular-nums">
            <span>
              今日の目標 {reviews_today} / {daily_goal}問
            </span>
            <span>今日の復習 {overview.due_count}件</span>
          </p>
          <GoalEditor goal={daily_goal} onSave={(goal) => save.mutate({ daily_goal: goal })} />
        </div>
      </section>

      <fieldset className="space-y-2.5">
        <legend className="mb-2.5 text-[15px] font-bold">何を学習する？</legend>
        <div className="overflow-hidden rounded-2xl border border-line">
          {ranges.map((r) => (
            <label
              key={r.value}
              className="flex items-center gap-3 border-b border-line px-4 py-3.5 last:border-b-0 has-checked:bg-accent-soft"
            >
              <input
                type="radio"
                name="status"
                value={r.value}
                checked={status === r.value}
                onChange={() => setStatus(r.value)}
                className="size-4.5 accent-accent"
              />
              <span className="flex-1 text-[15px]">{r.label}</span>
              <span className="text-sm text-muted tabular-nums">{r.count}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="space-y-2.5">
        <legend className="mb-2.5 text-[15px] font-bold">どうやって？</legend>
        <div className="flex flex-wrap gap-2">
          {modes.map(([value, label]) => (
            <label
              key={value}
              className="cursor-pointer rounded-full border border-line px-3.5 py-2 text-sm has-checked:border-ink has-checked:bg-ink has-checked:font-bold has-checked:text-white has-focus-visible:outline-2 has-focus-visible:outline-accent"
            >
              <input
                type="radio"
                name="quiz_type"
                value={value}
                checked={quizType === value}
                onChange={() => setQuizType(value)}
                className="sr-only"
              />
              {label}
            </label>
          ))}
        </div>
        {modeHint && <p className="text-xs text-muted">{modeHint}</p>}
      </fieldset>

      <section className="space-y-3">
        <h3 className="text-[15px] font-bold">問題数と制限時間</h3>
        <ChipGroup
          label="1回の問題数"
          options={SESSION_SIZES}
          value={overview.session_size as (typeof SESSION_SIZES)[number]}
          format={(n) => `${n}問`}
          onPick={(n) => save.mutate({ session_size: n })}
        />
        <ChipGroup
          label="1問の制限時間"
          options={TIME_LIMITS}
          value={overview.time_limit_seconds as (typeof TIME_LIMITS)[number]}
          format={(n) => (n === null ? 'なし' : `${n}秒`)}
          onPick={(n) => save.mutate({ time_limit_seconds: n })}
        />
        <p className="text-xs text-muted">時間切れは「わからない」と同じ扱いになります。</p>
        {save.isError && (
          <p role="alert" className="text-sm text-red-700">
            {save.error.message}
          </p>
        )}
      </section>

      <div className="sticky bottom-[72px] -mx-5 bg-white px-5 pt-3 pb-3">
        <button
          type="button"
          disabled={starting}
          onClick={() => {
            // Listening reads each question aloud; iPhone only allows that after a tap.
            if (quizType === 'listening') unlockSpeech()
            onStart(
              {
                status,
                limit: overview.session_size,
                quiz_type: quizType === 'listening' ? 'en_to_ja' : quizType,
              },
              quizType === 'listening',
            )
          }}
          className="w-full rounded-full bg-accent py-4 text-[17px] font-bold text-white shadow-md hover:bg-accent-strong disabled:opacity-50"
        >
          学習を始める
        </button>
      </div>
    </div>
  )
}
