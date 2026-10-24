import { Link } from 'react-router'
import { formatJapanDate } from '../lib/date'
import { COLUMN_BG, COLUMN_TEXT, type Recall, recallLabel } from '../lib/recall'
import type { EntrySummary, EntryType } from '../types/entry'

const TYPE_LABELS: Record<EntryType, string> = { word: '単語', phrase: 'フレーズ' }

interface EntryListProps {
  entries: EntrySummary[]
  onDelete: (id: number) => void
  filtered?: boolean
  selectedIds?: ReadonlySet<number>
  onToggleSelect?: (id: number) => void
  /** Recall per entry id, from the board; rows without one show no recall. */
  recall?: ReadonlyMap<number, Recall>
}

function RecallBadge({ recall }: { recall: Recall }) {
  const percent = recall.retention === null ? null : Math.round(recall.retention * 100)
  return (
    <div className="flex w-16 flex-col items-end gap-1.5">
      <span
        className={`text-[11px] font-bold ${percent === null ? 'text-muted' : COLUMN_TEXT[recall.column]}`}
      >
        {recallLabel(recall)}
      </span>
      {percent !== null && (
        <span
          role="meter"
          aria-label={`記憶 ${percent}%`}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={percent}
          className="block h-1 w-14 overflow-hidden rounded-full bg-line-soft"
        >
          <span
            className={`block h-full ${COLUMN_BG[recall.column]}`}
            style={{ width: `${percent}%` }}
          />
        </span>
      )}
    </div>
  )
}

export function EntryList({
  entries,
  onDelete,
  filtered = false,
  selectedIds,
  onToggleSelect,
  recall,
}: EntryListProps) {
  if (entries.length === 0) {
    return (
      <p className="rounded-2xl border border-dashed border-line p-8 text-center text-muted">
        {filtered
          ? '条件に合う登録がありません。'
          : 'まだ登録がありません。よく使う日本語を登録してみましょう。'}
      </p>
    )
  }

  return (
    <ul>
      {entries.map((entry) => {
        const entryRecall = recall?.get(entry.id)
        return (
          <li key={entry.id} className="flex items-center gap-3 border-b border-line-soft py-3.5">
            {selectedIds && onToggleSelect && (
              <input
                type="checkbox"
                aria-label={`「${entry.japanese_text}」を選択`}
                checked={selectedIds.has(entry.id)}
                onChange={() => onToggleSelect(entry.id)}
                className="size-5 shrink-0 accent-accent"
              />
            )}
            <div className="min-w-0 flex-1 space-y-1">
              <Link
                to={`/entries/${entry.id}`}
                className="block text-[17px] font-bold break-words hover:text-accent"
              >
                <span aria-hidden="true">「</span>
                <span>{entry.japanese_text}</span>
                <span aria-hidden="true">」</span>
              </Link>
              {entry.first_expression ? (
                <p className="ml-2 font-serif text-[15px] break-words text-ink-soft">
                  {entry.first_expression}
                  {entry.expression_count > 1 && (
                    <span className="ml-2 font-sans text-xs text-muted">
                      ほか{entry.expression_count - 1}件
                    </span>
                  )}
                </p>
              ) : (
                <p className="ml-2 text-sm text-muted">英語表現なし</p>
              )}
              <div className="ml-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-muted">
                <span>{TYPE_LABELS[entry.type]}</span>
                {entry.tags.map((tag) => (
                  <span
                    key={tag.id}
                    className="rounded-full bg-line-soft px-2 py-0.5 text-ink-soft"
                  >
                    {tag.name}
                  </span>
                ))}
                <span>{formatJapanDate(entry.created_at)} 追加</span>
              </div>
            </div>
            {entryRecall && <RecallBadge recall={entryRecall} />}
            <button
              type="button"
              onClick={() => onDelete(entry.id)}
              aria-label={`「${entry.japanese_text}」を削除`}
              className="shrink-0 rounded-full px-2 py-1 text-xs text-muted hover:bg-red-50 hover:text-red-700"
            >
              削除
            </button>
          </li>
        )
      })}
    </ul>
  )
}
