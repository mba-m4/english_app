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
      <Link to="/entries" className="text-sm text-accent hover:underline">
        ← 翻訳したフレーズへ戻る
      </Link>

      {actionError && (
        <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
          {actionError.message}
        </p>
      )}

      {entry.isError ? (
        <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
          {entry.error.message}
        </p>
      ) : !entry.data ? (
        <p className="text-muted">読み込み中…</p>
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
                <span className="rounded-full bg-accent-soft px-2.5 py-0.5 text-xs text-accent">
                  {TYPE_LABELS[entry.data.type]}
                </span>
                <button
                  type="button"
                  onClick={() => {
                    editEntry.reset()
                    setEditingEntry(true)
                  }}
                  aria-label="フレーズを編集"
                  className="ml-auto rounded px-2 py-1 text-sm text-muted hover:bg-accent-soft hover:text-accent"
                >
                  編集
                </button>
              </div>
              <h2 className="text-[28px] leading-snug font-bold tracking-wide break-words">
                <span aria-hidden="true">「</span>
                {entry.data.japanese_text}
                <span aria-hidden="true">」</span>
              </h2>
              {entry.data.note && <p className="text-sm text-muted">{entry.data.note}</p>}
              {entry.data.tags.length > 0 && (
                <ul aria-label="タグ" className="flex flex-wrap gap-1.5">
                  {entry.data.tags.map((tag) => (
                    <li
                      key={tag.id}
                      className="rounded-full bg-line-soft px-2.5 py-0.5 text-xs text-ink-soft"
                    >
                      {tag.name}
                    </li>
                  ))}
                </ul>
              )}
            </header>
          )}

          {entry.data.expressions.length === 0 ? (
            <p className="rounded-lg border border-dashed border-line p-6 text-center text-muted">
              英語表現はまだありません。
            </p>
          ) : (
            <ul className="divide-y divide-line-soft border-y border-line-soft">
              {entry.data.expressions.map((expression) => (
                <li key={expression.id} className="space-y-3 py-4">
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
                      <div className="flex items-center gap-2">
                        <span className="min-w-0 flex-1 font-serif text-xl break-words">
                          {expression.english_text}
                        </span>
                        <SpeakButton text={expression.english_text} />
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded-full border border-line px-2 py-0.5 text-[11px] text-ink-soft">
                          {expression.formality}
                        </span>
                        <span className="text-[11px] text-muted">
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
                            className="rounded-full px-2.5 py-1 text-xs text-muted hover:bg-accent-soft hover:text-accent"
                          >
                            編集
                          </button>
                          {canDeleteExpressions && (
                            <button
                              type="button"
                              onClick={() => handleDeleteExpression(expression)}
                              disabled={removeExpression.isPending}
                              aria-label={`「${expression.english_text}」を削除`}
                              className="rounded-full px-2.5 py-1 text-xs text-muted hover:bg-red-50 hover:text-red-700 disabled:opacity-50"
                            >
                              削除
                            </button>
                          )}
                        </div>
                      </div>
                      {expression.nuance && (
                        <p className="text-sm text-ink-soft">{expression.nuance}</p>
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
              className="rounded-lg border border-line bg-white p-4"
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
              className="mr-2 rounded-xl border border-line px-4 py-2 text-sm text-ink-soft hover:bg-line-soft"
            >
              英語表現を手で追加
            </button>
          )}

          {suggest.data ? (
            <section aria-label="AIの追加提案" className="space-y-2">
              {newSuggestions.length === 0 ? (
                <p className="text-sm text-muted">新しい表現は見つかりませんでした</p>
              ) : (
                <SuggestionList suggestions={newSuggestions} />
              )}
              <div className="flex gap-2">
                {newSuggestions.length > 0 && (
                  <button
                    type="button"
                    onClick={() => addSuggested.mutate(newSuggestions.map(fromSuggestion))}
                    disabled={addSuggested.isPending}
                    className="rounded-full bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-strong disabled:opacity-50"
                  >
                    提案をすべて追加
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => suggest.reset()}
                  className="rounded-xl px-4 py-2 text-sm text-muted hover:bg-line-soft"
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
              className="rounded-full border border-accent px-4 py-2 text-sm font-medium text-accent hover:bg-accent-soft disabled:opacity-50"
            >
              {suggest.isPending ? '提案を生成中…' : 'AIに別の言い方を提案してもらう'}
            </button>
          )}

          {entry.data.similar_entries.length > 0 && (
            <section aria-label="類似フレーズ" className="space-y-2">
              <h3 className="text-sm font-medium text-ink-soft">類似フレーズ</h3>
              <ul className="flex flex-wrap gap-2">
                {entry.data.similar_entries.map((s) => (
                  <li key={s.entry_id}>
                    <Link
                      to={`/entries/${s.entry_id}`}
                      className="inline-block rounded-full border border-line bg-white px-3 py-1 text-sm hover:border-accent hover:text-accent"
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
