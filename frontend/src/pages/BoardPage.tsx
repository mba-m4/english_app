import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { getStudyBoard } from '../api/study'
import { listTags } from '../api/tags'
import type { EntryType } from '../types/entry'
import { COLUMN_BG, COLUMN_LABELS } from '../lib/recall'
import type { BoardCard, BoardColumn } from '../types/study'

const COLUMNS: BoardColumn[] = ['not_yet', 'learning', 'remembered']

const selectClass = 'rounded-full border border-line bg-white px-3 py-1.5 text-sm'

/** "2026-11-09" → "11/9" */
function monthDay(isoDate: string): string {
  const [, month, day] = isoDate.split('-').map(Number)
  return `${month}/${day}`
}

function Card({ card, column }: { card: BoardCard; column: BoardColumn }) {
  const percent = card.retention === null ? null : Math.round(card.retention * 100)
  return (
    <li>
      <Link
        to={`/entries/${card.entry_id}`}
        className="block space-y-1.5 rounded-2xl border border-line bg-white px-3.5 py-3 hover:border-accent"
      >
        <p className="text-[15px] font-bold break-words">
          <span aria-hidden="true">「</span>
          {card.japanese_text}
          <span aria-hidden="true">」</span>
        </p>
        <p className="font-serif text-sm break-words text-ink-soft">
          {card.english_text}
          {card.expression_count > 1 && (
            <span className="ml-2 font-sans text-xs text-muted">
              ほか{card.expression_count - 1}件
            </span>
          )}
        </p>
        {percent === null ? (
          <p className="text-xs text-muted">未学習</p>
        ) : (
          <div className="flex items-center gap-2">
            <div
              role="meter"
              aria-label={`記憶 ${percent}%`}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={percent}
              className="h-1 flex-1 overflow-hidden rounded-full bg-line-soft"
            >
              <div className={`h-full ${COLUMN_BG[column]}`} style={{ width: `${percent}%` }} />
            </div>
            <p className="flex gap-2 text-[11px] text-muted tabular-nums">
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
      <h2 className="text-[26px] font-bold tracking-wide">覚えたボード</h2>
      {board.data && (
        <div aria-hidden="true" className="flex h-2.5 gap-0.5 overflow-hidden rounded-full">
          {COLUMNS.map((column) => (
            <span
              key={column}
              className={COLUMN_BG[column]}
              style={{ flexGrow: board.data.columns[column].length }}
            />
          ))}
        </div>
      )}
      <p className="text-xs text-muted">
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
        <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
          {board.error.message}
        </p>
      ) : !board.data ? (
        <p className="text-muted">読み込み中…</p>
      ) : (
        // On a phone the columns scroll sideways with the next one peeking in.
        <div className="-mx-5 flex snap-x snap-mandatory gap-3 overflow-x-auto px-5 pb-2 md:mx-0 md:grid md:grid-cols-3 md:overflow-visible md:px-0">
          {COLUMNS.map((column) => {
            const cards = board.data.columns[column]
            const label = COLUMN_LABELS[column]
            return (
              <section
                key={column}
                aria-label={label}
                className="w-[78%] shrink-0 snap-start space-y-2.5 rounded-2xl bg-paper-dim p-3 md:w-auto"
              >
                <h3 className="flex items-center gap-2 text-[15px] font-bold">
                  <span
                    aria-hidden="true"
                    className={`size-2.5 rounded-full ${COLUMN_BG[column]}`}
                  />
                  {label}
                  <span className="text-[13px] font-normal text-muted">{cards.length}件</span>
                </h3>
                <ul className="space-y-2">
                  {cards.map((card) => (
                    <Card key={card.entry_id} card={card} column={column} />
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
