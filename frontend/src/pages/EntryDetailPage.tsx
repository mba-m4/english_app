import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useParams } from 'react-router'
import { suggestExpressions } from '../api/ai'
import { addExpressions, getEntry, updateEntry } from '../api/entries'
import { deleteExpression, updateExpression } from '../api/expressions'
import { EntryEditForm } from '../components/EntryEditForm'
import { ExampleSentenceList } from '../components/ExampleSentenceList'
import { ExpressionEditForm } from '../components/ExpressionEditForm'
import { SpeakButton } from '../components/SpeakButton'
import { SuggestionList } from '../components/SuggestionList'
import { fromSuggestion } from '../lib/suggestions'
import type {
  EntryType,
  EntryUpdate,
  Expression,
  ExpressionCreate,
  ExpressionSource,
  ExpressionUpdate,
} from '../types/entry'

const TYPE_LABELS: Record<EntryType, string> = { word: '単語', phrase: 'フレーズ' }
const SOURCE_LABELS: Record<ExpressionSource, string> = { ai: 'AI', manual: '手動' }

const normalize = (text: string) => text.trim().toLowerCase()

export function EntryDetailPage() {
  const id = Number(useParams().id)
  const queryClient = useQueryClient()
  const entry = useQuery({ queryKey: ['entry', id], queryFn: () => getEntry(id) })
  const [editingId, setEditingId] = useState<number>()
  const [editingEntry, setEditingEntry] = useState(false)
  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ['entry', id] })
    queryClient.invalidateQueries({ queryKey: ['entries'] })
  }
  const removeExpression = useMutation({
    mutationFn: (expressionId: number) => deleteExpression(expressionId),
    onSuccess: refresh,
  })
  const editEntry = useMutation({
    mutationFn: (data: EntryUpdate) => updateEntry(id, data),
    onSuccess: () => {
      setEditingEntry(false)
      refresh()
    },
  })
  const editExpression = useMutation({
    mutationFn: ({ expressionId, data }: { expressionId: number; data: ExpressionUpdate }) =>
      updateExpression(expressionId, data),
    onSuccess: () => {
      setEditingId(undefined)
      refresh()
    },
  })

  const handleDeleteExpression = (expression: Expression) => {
    if (window.confirm(`「${expression.english_text}」を削除しますか？`)) {
      removeExpression.mutate(expression.id)
    }
  }
  const canDeleteExpressions = (entry.data?.expressions.length ?? 0) > 1
  const suggest = useMutation({ mutationFn: (text: string) => suggestExpressions(text) })
  const addSuggested = useMutation({
    mutationFn: (expressions: ExpressionCreate[]) => addExpressions(id, expressions),
    onSuccess: () => {
      suggest.reset()
      refresh()
    },
  })
  const [addingManual, setAddingManual] = useState(false)
  const addManual = useMutation({
    mutationFn: (data: ExpressionUpdate) =>
      addExpressions(id, [
        {
          english_text: data.english_text ?? '',
          formality: data.formality ?? 'casual',
          nuance: data.nuance,
          source: 'manual',
        },
      ]),
    onSuccess: () => {
      setAddingManual(false)
      refresh()
    },
  })
  // The AI may repeat expressions the entry already has; only offer the new ones.
  const existing = new Set(entry.data?.expressions.map((e) => normalize(e.english_text)))
  const newSuggestions = (suggest.data?.expressions ?? []).filter(
    (s) => !existing.has(normalize(s.english_text)),
  )

  const actionError =
    editEntry.error ??
    removeExpression.error ??
    editExpression.error ??
    suggest.error ??
    addSuggested.error ??
    addManual.error

  return (
    <div className="space-y-4">
      <Link to="/" className="text-sm text-emerald-800 hover:underline">
        ← 一覧へ戻る
      </Link>

      {actionError && (
        <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
          {actionError.message}
        </p>
      )}

      {entry.isError ? (
        <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
          {entry.error.message}
        </p>
      ) : !entry.data ? (
        <p className="text-stone-500">読み込み中…</p>
      ) : (
        <article className="space-y-4">
          {editingEntry ? (
            <EntryEditForm
              entry={entry.data}
              busy={editEntry.isPending}
              onSave={(data) => editEntry.mutate(data)}
              onCancel={() => setEditingEntry(false)}
            />
          ) : (
            <header className="space-y-1">
              <div className="flex items-center gap-2">
                <span className="rounded bg-emerald-50 px-2 py-0.5 text-xs text-emerald-800">
                  {TYPE_LABELS[entry.data.type]}
                </span>
                <button
                  type="button"
                  onClick={() => {
                    editEntry.reset()
                    setEditingEntry(true)
                  }}
                  aria-label="フレーズを編集"
                  className="ml-auto rounded px-2 py-1 text-sm text-stone-500 hover:bg-emerald-50 hover:text-emerald-800"
                >
                  編集
                </button>
              </div>
              <h2 className="text-xl font-semibold break-words">{entry.data.japanese_text}</h2>
              {entry.data.note && <p className="text-sm text-stone-600">{entry.data.note}</p>}
              {entry.data.tags.length > 0 && (
                <ul aria-label="タグ" className="flex flex-wrap gap-1.5">
                  {entry.data.tags.map((tag) => (
                    <li
                      key={tag.id}
                      className="rounded-full bg-stone-100 px-2.5 py-0.5 text-xs text-stone-700"
                    >
                      {tag.name}
                    </li>
                  ))}
                </ul>
              )}
            </header>
          )}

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
                  {editingId === expression.id ? (
                    <ExpressionEditForm
                      expression={expression}
                      busy={editExpression.isPending}
                      onSave={(data) =>
                        editExpression.mutate({ expressionId: expression.id, data })
                      }
                      onCancel={() => setEditingId(undefined)}
                    />
                  ) : (
                    <>
                      <div className="flex flex-wrap items-baseline gap-2">
                        <span className="text-lg font-medium break-words">
                          {expression.english_text}
                        </span>
                        <SpeakButton text={expression.english_text} />
                        <span className="rounded bg-stone-100 px-2 py-0.5 text-xs text-stone-700">
                          {expression.formality}
                        </span>
                        <span className="text-xs text-stone-500">
                          {SOURCE_LABELS[expression.source]}
                        </span>
                        <div className="ml-auto flex shrink-0 gap-1">
                          <button
                            type="button"
                            onClick={() => {
                              editExpression.reset()
                              setEditingId(expression.id)
                            }}
                            aria-label={`「${expression.english_text}」を編集`}
                            className="rounded px-2 py-1 text-sm text-stone-500 hover:bg-emerald-50 hover:text-emerald-800"
                          >
                            編集
                          </button>
                          {canDeleteExpressions && (
                            <button
                              type="button"
                              onClick={() => handleDeleteExpression(expression)}
                              disabled={removeExpression.isPending}
                              aria-label={`「${expression.english_text}」を削除`}
                              className="rounded px-2 py-1 text-sm text-stone-500 hover:bg-red-50 hover:text-red-700 disabled:opacity-50"
                            >
                              削除
                            </button>
                          )}
                        </div>
                      </div>
                      {expression.nuance && (
                        <p className="text-sm text-stone-700">{expression.nuance}</p>
                      )}
                    </>
                  )}
                  <ExampleSentenceList expression={expression} onChanged={refresh} />
                </li>
              ))}
            </ul>
          )}

          {addingManual ? (
            <section
              aria-label="英語表現の手動追加"
              className="rounded-lg border border-stone-200 bg-white p-4"
            >
              <ExpressionEditForm
                busy={addManual.isPending}
                onSave={(data) => addManual.mutate(data)}
                onCancel={() => setAddingManual(false)}
              />
            </section>
          ) : (
            <button
              type="button"
              onClick={() => {
                addManual.reset()
                setAddingManual(true)
              }}
              className="mr-2 rounded-md border border-stone-300 px-4 py-2 text-sm text-stone-700 hover:bg-stone-50"
            >
              英語表現を手で追加
            </button>
          )}

          {suggest.data ? (
            <section aria-label="AIの追加提案" className="space-y-2">
              {newSuggestions.length === 0 ? (
                <p className="text-sm text-stone-600">新しい表現は見つかりませんでした</p>
              ) : (
                <SuggestionList suggestions={newSuggestions} />
              )}
              <div className="flex gap-2">
                {newSuggestions.length > 0 && (
                  <button
                    type="button"
                    onClick={() => addSuggested.mutate(newSuggestions.map(fromSuggestion))}
                    disabled={addSuggested.isPending}
                    className="rounded-md bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
                  >
                    提案をすべて追加
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => suggest.reset()}
                  className="rounded-md px-4 py-2 text-sm text-stone-600 hover:bg-stone-100"
                >
                  閉じる
                </button>
              </div>
            </section>
          ) : (
            <button
              type="button"
              onClick={() => suggest.mutate(entry.data.japanese_text)}
              disabled={suggest.isPending}
              className="rounded-md border border-emerald-700 px-4 py-2 text-sm font-medium text-emerald-800 hover:bg-emerald-50 disabled:opacity-50"
            >
              {suggest.isPending ? '提案を生成中…' : 'AIに別の言い方を提案してもらう'}
            </button>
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
