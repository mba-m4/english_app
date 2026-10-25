import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { suggestExpressions } from '../api/ai'
import { addExpressions, createEntry, findDuplicates } from '../api/entries'
import { DuplicateDialog } from '../components/DuplicateDialog'
import { SuggestionList } from '../components/SuggestionList'
import { TagPicker } from '../components/TagPicker'
import { ErrorAlert, PageHeader } from '../components/TileGrid'
import { fromSuggestion } from '../lib/suggestions'
import type { EntryCreate, ExpressionCreate, SimilarEntry } from '../types/entry'

/** Translator-style page: Japanese or English in, English expressions out, then save. */
export function TranslatePage() {
  const queryClient = useQueryClient()
  const [text, setText] = useState('')
  const [missingText, setMissingText] = useState(false)
  const [tagIds, setTagIds] = useState<number[]>([])
  const [pending, setPending] = useState<{ entry: EntryCreate; duplicates: SimilarEntry[] }>()
  const [savedId, setSavedId] = useState<number>()

  const generate = useMutation({
    mutationFn: (input: string) => suggestExpressions(input),
    onMutate: () => setSavedId(undefined),
    // Preselect the AI's scenes; the picker still lets the user change them.
    onSuccess: (data) => setTagIds(data.suggested_tag_ids),
  })
  const onSaved = (entryId: number) => {
    for (const key of ['entries', 'vocab', 'vocab-overview']) {
      queryClient.invalidateQueries({ queryKey: [key] })
    }
    setSavedId(entryId)
  }
  const checkDuplicates = useMutation({ mutationFn: (t: string) => findDuplicates(t) })
  const create = useMutation({
    mutationFn: (data: EntryCreate) => createEntry(data),
    onSuccess: (entry) => onSaved(entry.id),
  })
  const merge = useMutation({
    mutationFn: ({ entryId, expressions }: { entryId: number; expressions: ExpressionCreate[] }) =>
      addExpressions(entryId, expressions),
    onSuccess: (entry) => onSaved(entry.id),
  })

  const submitGenerate = (e: React.FormEvent) => {
    e.preventDefault()
    const input = text.trim()
    setMissingText(!input)
    if (input) generate.mutate(input)
  }

  const save = async () => {
    const result = generate.data
    if (!result) return
    const entry: EntryCreate = {
      type: 'phrase',
      japanese_text: result.japanese_text,
      note: null,
      tag_ids: tagIds,
      expressions: result.expressions.map(fromSuggestion),
    }
    let duplicates: SimilarEntry[]
    try {
      duplicates = await checkDuplicates.mutateAsync(result.japanese_text)
    } catch {
      return // shown via checkDuplicates.error
    }
    if (duplicates.length > 0) setPending({ entry, duplicates })
    else create.mutate(entry)
  }

  const result = generate.data
  const inputWasEnglish = result && result.japanese_text !== generate.variables
  const error = generate.error ?? checkDuplicates.error ?? create.error ?? merge.error

  return (
    <div className="space-y-5">
      <PageHeader title="翻訳" back={{ to: '/', label: 'ホーム' }} />

      <form onSubmit={submitGenerate} noValidate className="space-y-3">
        <textarea
          aria-label="翻訳する文"
          placeholder="日本語か英語を入力"
          rows={3}
          value={text}
          onChange={(e) => setText(e.target.value)}
          className="w-full resize-y rounded-2xl border border-line bg-white px-4 py-3 text-lg focus:border-accent focus:outline-none"
        />
        {missingText && <p className="text-sm text-red-700">日本語か英語を入力してください</p>}
        <button
          type="submit"
          disabled={generate.isPending}
          className="w-full rounded-full bg-accent py-3 font-bold text-white hover:bg-accent-strong disabled:opacity-50"
        >
          {generate.isPending ? '生成中…' : '生成'}
        </button>
      </form>

      {error && <ErrorAlert error={error} />}

      {result && (
        <>
          {inputWasEnglish && (
            <section aria-label="日本語訳" className="space-y-1">
              <h3 className="text-sm font-bold text-ink-soft">日本語訳</h3>
              <p className="text-lg">{result.japanese_text}</p>
            </section>
          )}

          {result.duplicate_candidates.length > 0 && (
            <div role="status" className="rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-900">
              すでに似た登録があります:{' '}
              {result.duplicate_candidates.map((c, i) => (
                <span key={c.entry_id}>
                  {i > 0 && '、'}
                  <Link to={`/entries/${c.entry_id}`} className="underline">
                    {c.japanese_text}
                  </Link>
                </span>
              ))}
            </div>
          )}

          <section aria-label="英語の言い方" className="space-y-2">
            <h3 className="text-sm font-bold text-ink-soft">英語の言い方</h3>
            <SuggestionList suggestions={result.expressions} />
          </section>

          <fieldset className="space-y-1">
            <legend className="text-sm font-bold text-ink-soft">シーン</legend>
            <TagPicker value={tagIds} onChange={setTagIds} />
          </fieldset>

          {savedId === undefined ? (
            <button
              type="button"
              onClick={save}
              disabled={checkDuplicates.isPending || create.isPending || merge.isPending}
              className="w-full rounded-full border border-ink py-3 font-bold hover:bg-line-soft disabled:opacity-50"
            >
              単語帳に保存
            </button>
          ) : (
            <div
              role="status"
              aria-label="保存しました"
              className="space-y-1 rounded-xl bg-accent-soft px-4 py-3 text-sm"
            >
              <p className="font-bold text-accent-strong">
                保存しました。使われている単語と熟語を単語帳に追加しました。
              </p>
              <Link to={`/entries/${savedId}`} className="text-accent underline">
                保存したフレーズを見る
              </Link>
            </div>
          )}
        </>
      )}

      {pending && (
        <DuplicateDialog
          japaneseText={pending.entry.japanese_text}
          candidates={pending.duplicates}
          busy={create.isPending || merge.isPending}
          onMerge={(entryId) => {
            merge.mutate({ entryId, expressions: pending.entry.expressions ?? [] })
            setPending(undefined)
          }}
          onCreateSeparately={() => {
            create.mutate(pending.entry)
            setPending(undefined)
          }}
          onCancel={() => setPending(undefined)}
        />
      )}
    </div>
  )
}
