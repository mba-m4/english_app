import { useState } from 'react'
import type { Tag } from '../../types/entry'
import type { MasteryStatus, QuizType, SessionRequest, StudyOverview } from '../../types/study'
import { canListen, canSpeak } from '../../lib/speech'
import { STATUS_LABELS } from './labels'

const SESSION_SIZE = 20

interface StudyHomeProps {
  overview: StudyOverview
  tags: Tag[]
  tagId: number | undefined
  onTagChange: (tagId: number | undefined) => void
  starting: boolean
  /** listening: play the English of an en_to_ja quiz instead of showing it. */
  onStart: (request: SessionRequest, listening: boolean) => void
}

export function StudyHome({
  overview,
  tags,
  tagId,
  onTagChange,
  starting,
  onStart,
}: StudyHomeProps) {
  const [status, setStatus] = useState<MasteryStatus | 'all'>('all')
  const [quizType, setQuizType] = useState<QuizType | 'listening'>('ja_to_en')

  const ranges: { value: MasteryStatus | 'all'; label: string; count: number }[] = [
    { value: 'all', label: 'すべて', count: overview.total },
    ...(Object.keys(STATUS_LABELS) as MasteryStatus[]).map((s) => ({
      value: s,
      label: STATUS_LABELS[s],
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
    ['cloze', '穴埋め（例文）', '例文の空欄に入る表現を選びます'],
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
        </div>
      </section>

      {tags.length > 0 && (
        <div className="flex items-center gap-2">
          <label htmlFor="study-tag" className="text-sm font-bold">
            タグ
          </label>
          <select
            id="study-tag"
            value={tagId ?? ''}
            onChange={(e) => onTagChange(e.target.value ? Number(e.target.value) : undefined)}
            className="rounded-full border border-line bg-white px-3 py-1.5 text-sm"
          >
            <option value="">すべてのタグ</option>
            {tags.map((tag) => (
              <option key={tag.id} value={tag.id}>
                {tag.name}
              </option>
            ))}
          </select>
        </div>
      )}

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

      <div className="sticky bottom-[72px] -mx-5 bg-white px-5 pt-3 pb-3">
        <button
          type="button"
          disabled={starting}
          onClick={() =>
            onStart(
              {
                status,
                limit: SESSION_SIZE,
                quiz_type: quizType === 'listening' ? 'en_to_ja' : quizType,
              },
              quizType === 'listening',
            )
          }
          className="w-full rounded-full bg-accent py-4 text-[17px] font-bold text-white shadow-md hover:bg-accent-strong disabled:opacity-50"
        >
          学習を始める
        </button>
      </div>
    </div>
  )
}
