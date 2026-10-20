import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { getStudyBoard } from '../api/study'
import { listTags } from '../api/tags'
import type { EntryType } from '../types/entry'
import type { BoardCard, BoardColumn } from '../types/study'

const COLUMNS: { key: BoardColumn; label: string; tone: string }[] = [
  { key: 'not_yet', label: '覚えていない', tone: 'border-red-200 bg-red-50/40' },
  { key: 'learning', label: '覚えかけ', tone: 'border-amber-200 bg-amber-50/40' },
  { key: 'remembered', label: '覚えた', tone: 'border-emerald-200 bg-emerald-50/40' },
]

const selectClass = 'rounded-md border border-stone-300 bg-white px-2 py-1.5 text-sm'

/** "2026-11-09" → "11/9" */
function monthDay(isoDate: string): string {
  const [, month, day] = isoDate.split('-').map(Number)
  return `${month}/${day}`
}

function Card({ card }: { card: BoardCard }) {
  const percent = card.retention === null ? null : Math.round(card.retention * 100)
  return (
    <li>
      <Link
        to={`/entries/${card.entry_id}`}
        className="block space-y-1.5 rounded-lg border border-stone-200 bg-white p-3 hover:border-emerald-600"
      >
        <p className="font-medium break-words">{card.japanese_text}</p>
        <p className="text-sm break-words text-stone-600">
          {card.english_text}
          {card.expression_count > 1 && (
            <span className="ml-2 text-xs text-stone-400">ほか{card.expression_count - 1}件</span>
          )}
        </p>
        {percent === null ? (
          <p className="text-xs text-stone-400">未学習</p>
        ) : (
          <div className="space-y-1">
            <div
              role="meter"
              aria-label={`記憶 ${percent}%`}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={percent}
              className="h-1.5 overflow-hidden rounded-full bg-stone-200"
            >
              <div
                className={`h-full rounded-full ${
                  percent >= 90 ? 'bg-emerald-600' : percent >= 70 ? 'bg-amber-500' : 'bg-red-500'
                }`}
                style={{ width: `${percent}%` }}
              />
            </div>
            <p className="flex justify-between text-xs text-stone-500 tabular-nums">
              <span>記憶 {percent}%</span>
              {card.due_date && <span>次の復習 {monthDay(card.due_date)}</span>}
            </p>
          </div>
        )}
      </Link>
    </li>
  )
}

export function BoardPage() {
  const [type, setType] = useState<EntryType>()
  const [tagId, setTagId] = useState<number>()
  const board = useQuery({
    queryKey: ['study-board', { type, tagId }],
    queryFn: () => getStudyBoard({ type, tagId }),
    placeholderData: keepPreviousData,
  })
  const tags = useQuery({ queryKey: ['tags'], queryFn: listTags })

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold">覚えたボード</h2>
      <p className="text-sm text-stone-600">
        学習すると右へ進みます。記憶の強さは忘却曲線で推定していて、復習しないまま時間が経つと左へ戻ります。
      </p>

      <div className="flex flex-wrap gap-2">
        <select
          aria-label="種類"
          value={type ?? ''}
          onChange={(e) => setType((e.target.value || undefined) as EntryType | undefined)}
          className={selectClass}
        >
          <option value="">単語・フレーズ</option>
          <option value="phrase">フレーズ</option>
          <option value="word">単語</option>
        </select>
        {tags.data && tags.data.length > 0 && (
          <select
            aria-label="タグ"
            value={tagId ?? ''}
            onChange={(e) => setTagId(e.target.value ? Number(e.target.value) : undefined)}
            className={selectClass}
          >
            <option value="">すべてのタグ</option>
            {tags.data.map((tag) => (
              <option key={tag.id} value={tag.id}>
                {tag.name}
              </option>
            ))}
          </select>
        )}
      </div>

      {board.isError ? (
        <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
          {board.error.message}
        </p>
      ) : !board.data ? (
        <p className="text-stone-500">読み込み中…</p>
      ) : (
        <div className="grid gap-3 md:grid-cols-3">
          {COLUMNS.map(({ key, label, tone }) => {
            const cards = board.data.columns[key]
            return (
              <section
                key={key}
                aria-label={label}
                className={`space-y-2 rounded-xl border p-3 ${tone}`}
              >
                <h3 className="flex items-baseline justify-between font-medium">
                  {label}
                  <span className="text-sm font-normal text-stone-500">{cards.length}件</span>
                </h3>
                <ul className="space-y-2">
                  {cards.map((card) => (
                    <Card key={card.entry_id} card={card} />
                  ))}
                </ul>
              </section>
            )
          })}
        </div>
      )}
    </div>
  )
}
