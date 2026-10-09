import { useQuery } from '@tanstack/react-query'
import { Link, useParams } from 'react-router'
import { getEntry } from '../api/entries'
import type { EntryType, ExpressionSource } from '../types/entry'

const TYPE_LABELS: Record<EntryType, string> = { word: '単語', phrase: 'フレーズ' }
const SOURCE_LABELS: Record<ExpressionSource, string> = { ai: 'AI', manual: '手動' }

export function EntryDetailPage() {
  const id = Number(useParams().id)
  const entry = useQuery({ queryKey: ['entry', id], queryFn: () => getEntry(id) })

  return (
    <div className="space-y-4">
      <Link to="/" className="text-sm text-emerald-800 hover:underline">
        ← 一覧へ戻る
      </Link>

      {entry.isError ? (
        <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
          {entry.error.message}
        </p>
      ) : !entry.data ? (
        <p className="text-stone-500">読み込み中…</p>
      ) : (
        <article className="space-y-4">
          <header className="space-y-1">
            <span className="rounded bg-emerald-50 px-2 py-0.5 text-xs text-emerald-800">
              {TYPE_LABELS[entry.data.type]}
            </span>
            <h2 className="text-xl font-semibold break-words">{entry.data.japanese_text}</h2>
            {entry.data.note && <p className="text-sm text-stone-600">{entry.data.note}</p>}
          </header>

          {entry.data.expressions.length === 0 ? (
            <p className="rounded-lg border border-dashed border-stone-300 p-6 text-center text-stone-500">
              英語表現はまだありません。
            </p>
          ) : (
            <ul className="space-y-3">
              {entry.data.expressions.map((expression) => (
                <li
                  key={expression.id}
                  className="space-y-2 rounded-lg border border-stone-200 bg-white p-4"
                >
                  <div className="flex flex-wrap items-baseline gap-2">
                    <span className="text-lg font-medium break-words">
                      {expression.english_text}
                    </span>
                    <span className="rounded bg-stone-100 px-2 py-0.5 text-xs text-stone-700">
                      {expression.formality}
                    </span>
                    <span className="text-xs text-stone-500">
                      {SOURCE_LABELS[expression.source]}
                    </span>
                  </div>
                  {expression.nuance && (
                    <p className="text-sm text-stone-700">{expression.nuance}</p>
                  )}
                  {expression.example_sentences.map((example) => (
                    <div key={example.id} className="border-l-2 border-emerald-200 pl-3 text-sm">
                      <p>{example.english_sentence}</p>
                      <p className="text-stone-500">{example.japanese_translation}</p>
                    </div>
                  ))}
                </li>
              ))}
            </ul>
          )}

          {entry.data.similar_entries.length > 0 && (
            <section aria-label="類似フレーズ" className="space-y-2">
              <h3 className="text-sm font-medium text-stone-700">類似フレーズ</h3>
              <ul className="flex flex-wrap gap-2">
                {entry.data.similar_entries.map((s) => (
                  <li key={s.entry_id}>
                    <Link
                      to={`/entries/${s.entry_id}`}
                      className="inline-block rounded-full border border-stone-300 bg-white px-3 py-1 text-sm hover:border-emerald-600 hover:text-emerald-800"
                    >
                      {s.japanese_text}
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </article>
      )}
    </div>
  )
}
