import { Link } from 'react-router'
import { formatJapanDate } from '../lib/date'
import type { EntrySummary, EntryType } from '../types/entry'

const TYPE_LABELS: Record<EntryType, string> = { word: '単語', phrase: 'フレーズ' }

interface EntryListProps {
  entries: EntrySummary[]
  onDelete: (id: number) => void
  filtered?: boolean
  selectedIds?: ReadonlySet<number>
  onToggleSelect?: (id: number) => void
}

export function EntryList({
  entries,
  onDelete,
  filtered = false,
  selectedIds,
  onToggleSelect,
}: EntryListProps) {
  if (entries.length === 0) {
    return (
      <p className="rounded-lg border border-dashed border-stone-300 p-8 text-center text-stone-500">
        {filtered
          ? '条件に合う登録がありません。'
          : 'まだ登録がありません。よく使う日本語を登録してみましょう。'}
      </p>
    )
  }

  return (
    <ul className="space-y-2">
      {entries.map((entry) => (
        <li
          key={entry.id}
          className="flex items-center gap-3 rounded-lg border border-stone-200 bg-white px-4 py-3"
        >
          {selectedIds && onToggleSelect && (
            <input
              type="checkbox"
              aria-label={`「${entry.japanese_text}」を選択`}
              checked={selectedIds.has(entry.id)}
              onChange={() => onToggleSelect(entry.id)}
              className="size-4 shrink-0 accent-emerald-700"
            />
          )}
          <span className="shrink-0 rounded bg-emerald-50 px-2 py-0.5 text-xs text-emerald-800">
            {TYPE_LABELS[entry.type]}
          </span>
          <div className="min-w-0 flex-1 space-y-1">
            <Link
              to={`/entries/${entry.id}`}
              className="block break-words hover:text-emerald-800 hover:underline"
            >
              {entry.japanese_text}
            </Link>
            {entry.first_expression ? (
              <p className="text-sm break-words text-stone-600">
                {entry.first_expression}
                {entry.expression_count > 1 && (
                  <span className="ml-2 text-xs text-stone-400">
                    ほか{entry.expression_count - 1}件
                  </span>
                )}
              </p>
            ) : (
              <p className="text-sm text-stone-400">英語表現なし</p>
            )}
            {entry.tags.length > 0 && (
              <div className="flex flex-wrap gap-1">
                {entry.tags.map((tag) => (
                  <span
                    key={tag.id}
                    className="rounded-full bg-stone-100 px-2 py-0.5 text-xs text-stone-600"
                  >
                    {tag.name}
                  </span>
                ))}
              </div>
            )}
          </div>
          <div className="shrink-0 text-right text-sm text-stone-500">
            <div className="text-xs">{formatJapanDate(entry.created_at)} 追加</div>
          </div>
          <button
            type="button"
            onClick={() => onDelete(entry.id)}
            aria-label={`「${entry.japanese_text}」を削除`}
            className="shrink-0 rounded px-2 py-1 text-sm text-stone-500 hover:bg-red-50 hover:text-red-700"
          >
            削除
          </button>
        </li>
      ))}
    </ul>
  )
}
