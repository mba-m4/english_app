import { Link } from 'react-router'
import type { EntrySummary, EntryType } from '../types/entry'

const TYPE_LABELS: Record<EntryType, string> = { word: '単語', phrase: 'フレーズ' }

interface EntryListProps {
  entries: EntrySummary[]
  onDelete: (id: number) => void
}

export function EntryList({ entries, onDelete }: EntryListProps) {
  if (entries.length === 0) {
    return (
      <p className="rounded-lg border border-dashed border-stone-300 p-8 text-center text-stone-500">
        まだ登録がありません。よく使う日本語を登録してみましょう。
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
          <span className="shrink-0 rounded bg-emerald-50 px-2 py-0.5 text-xs text-emerald-800">
            {TYPE_LABELS[entry.type]}
          </span>
          <Link
            to={`/entries/${entry.id}`}
            className="min-w-0 flex-1 break-words hover:text-emerald-800 hover:underline"
          >
            {entry.japanese_text}
          </Link>
          <span className="shrink-0 text-sm text-stone-500">表現 {entry.expression_count}件</span>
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
