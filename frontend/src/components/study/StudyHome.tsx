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

  return (
    <div className="space-y-5">
      <p className="text-lg font-semibold">今日の復習 {overview.due_count}件</p>

      <div className="space-y-1">
        <p className="flex items-center justify-between text-sm">
          <span className="tabular-nums">
            今日の目標 {reviews_today} / {daily_goal}問
          </span>
          {reviews_today >= daily_goal && (
            <span className="font-medium text-emerald-800">目標達成！</span>
          )}
        </p>
        <div
          role="progressbar"
          aria-label="今日の目標"
          aria-valuemin={0}
          aria-valuemax={daily_goal}
          aria-valuenow={progress}
          className="h-2 overflow-hidden rounded-full bg-stone-200"
        >
          <div
            className="h-full rounded-full bg-emerald-600"
            style={{ width: `${(progress / daily_goal) * 100}%` }}
          />
        </div>
      </div>

      {tags.length > 0 && (
        <div className="flex items-center gap-2">
          <label htmlFor="study-tag" className="text-sm font-medium">
            タグ
          </label>
          <select
            id="study-tag"
            value={tagId ?? ''}
            onChange={(e) => onTagChange(e.target.value ? Number(e.target.value) : undefined)}
            className="rounded-md border border-stone-300 bg-white px-2 py-1.5 text-sm"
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

      <fieldset className="space-y-2">
        <legend className="mb-1 text-sm font-medium">出題範囲</legend>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          {ranges.map((r) => (
            <label
              key={r.value}
              className="flex items-center justify-between gap-2 rounded-lg border border-stone-200 bg-white px-3 py-2 has-checked:border-emerald-700 has-checked:bg-emerald-50"
            >
              <span className="flex items-center gap-2">
                <input
                  type="radio"
                  name="status"
                  value={r.value}
                  checked={status === r.value}
                  onChange={() => setStatus(r.value)}
                  className="accent-emerald-700"
                />
                {r.label}
              </span>
              <span className="text-sm text-stone-500 tabular-nums">{r.count}</span>
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset className="flex flex-wrap gap-4 text-sm">
        <legend className="mb-1 text-sm font-medium">出題形式</legend>
        {(
          [
            ['ja_to_en', '日本語 → 英語'],
            ['en_to_ja', '英語 → 日本語'],
            ['ja_to_en_input', '日本語 → 英語（入力）'],
            ['flashcard', 'フラッシュカード（自己採点）'],
            ['cloze', '穴埋め（例文）'],
            ...(canListen() ? [['speaking', '発話（英語で話す）'] as const] : []),
            ...(canSpeak() ? [['listening', '聞き取り（英語音声 → 日本語）'] as const] : []),
          ] as const
        ).map(([value, label]) => (
          <label key={value} className="flex items-center gap-1">
            <input
              type="radio"
              name="quiz_type"
              value={value}
              checked={quizType === value}
              onChange={() => setQuizType(value)}
              className="accent-emerald-700"
            />
            {label}
          </label>
        ))}
      </fieldset>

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
        className="rounded-md bg-emerald-700 px-5 py-2.5 font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
      >
        学習を始める
      </button>
    </div>
  )
}
