import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate } from 'react-router'
import { z } from 'zod'
import { suggestExpressions } from '../api/ai'
import { addExpressions, createEntry, findDuplicates } from '../api/entries'
import { DuplicateDialog } from '../components/DuplicateDialog'
import { SuggestionList } from '../components/SuggestionList'
import { TagPicker } from '../components/TagPicker'
import { fromSuggestion } from '../lib/suggestions'
import type { EntryCreate, ExpressionCreate, SimilarEntry } from '../types/entry'

const schema = z.object({
  type: z.enum(['word', 'phrase']),
  japanese_text: z.string().trim().min(1, '日本語を入力してください'),
  note: z.string().trim(),
  english_text: z.string().trim(),
  formality: z.enum(['casual', 'neutral', 'formal', 'slang']),
})

type FormValues = z.infer<typeof schema>

const DEFAULT_VALUES: FormValues = {
  type: 'phrase',
  japanese_text: '',
  note: '',
  english_text: '',
  formality: 'casual',
}

const inputClass =
  'w-full rounded-xl border border-line bg-white px-3 py-2 focus:border-accent focus:outline-none'

export function NewEntryPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [missingExpression, setMissingExpression] = useState(false)
  const [tagIds, setTagIds] = useState<number[]>([])
  const [pending, setPending] = useState<{ entry: EntryCreate; duplicates: SimilarEntry[] }>()

  const {
    register,
    handleSubmit,
    trigger,
    getValues,
    formState: { errors },
  } = useForm<FormValues>({ resolver: zodResolver(schema), defaultValues: DEFAULT_VALUES })

  const suggest = useMutation({
    mutationFn: (text: string) => suggestExpressions(text),
    // Preselect the AI's scenes; the picker still lets the user change them.
    onSuccess: (data) => setTagIds((ids) => [...new Set([...ids, ...data.suggested_tag_ids])]),
  })
  const openSaved = (entryId: number) => {
    queryClient.invalidateQueries({ queryKey: ['entries'] })
    queryClient.invalidateQueries({ queryKey: ['entry', entryId] })
    navigate(`/entries/${entryId}`)
  }
  const checkDuplicates = useMutation({ mutationFn: (text: string) => findDuplicates(text) })
  const create = useMutation({
    mutationFn: (data: EntryCreate) => createEntry(data),
    onSuccess: (entry) => openSaved(entry.id),
  })
  const merge = useMutation({
    mutationFn: ({ entryId, expressions }: { entryId: number; expressions: ExpressionCreate[] }) =>
      addExpressions(entryId, expressions),
    onSuccess: (entry) => openSaved(entry.id),
  })

  const handleSuggest = async () => {
    if (await trigger('japanese_text')) {
      suggest.mutate(getValues('japanese_text').trim())
    }
  }

  const submit = handleSubmit(async (values) => {
    const adopted = (suggest.data?.expressions ?? []).map(fromSuggestion)
    const manual: ExpressionCreate[] = values.english_text
      ? [{ english_text: values.english_text, formality: values.formality, source: 'manual' }]
      : []
    const expressions = [...adopted, ...manual]
    setMissingExpression(expressions.length === 0)
    if (expressions.length === 0) return
    const entry: EntryCreate = {
      type: values.type,
      japanese_text: values.japanese_text,
      note: values.note || null,
      tag_ids: tagIds,
      expressions,
    }
    let duplicates: SimilarEntry[]
    try {
      duplicates = await checkDuplicates.mutateAsync(values.japanese_text)
    } catch {
      return // shown via checkDuplicates.error
    }
    if (duplicates.length > 0) {
      setPending({ entry, duplicates })
    } else {
      create.mutate(entry)
    }
  })

  const error = suggest.error ?? checkDuplicates.error ?? create.error ?? merge.error

  return (
    <div className="space-y-4">
      <Link to="/" className="text-sm text-accent hover:underline">
        ← 一覧へ戻る
      </Link>
      <h2 className="text-[26px] font-bold tracking-wide">新規登録</h2>

      <form onSubmit={submit} noValidate className="space-y-4">
        <div className="space-y-3 rounded-lg bg-white p-4 shadow-sm">
          <fieldset className="flex gap-4 text-sm">
            <legend className="sr-only">種類</legend>
            <label className="flex items-center gap-1">
              <input type="radio" value="phrase" {...register('type')} />
              フレーズ
            </label>
            <label className="flex items-center gap-1">
              <input type="radio" value="word" {...register('type')} />
              単語
            </label>
          </fieldset>

          <div>
            <label htmlFor="japanese_text" className="mb-1 block text-sm font-medium">
              日本語
            </label>
            <input
              id="japanese_text"
              className={inputClass}
              placeholder="例: あいつマジむかつくんだよねー"
              aria-invalid={errors.japanese_text ? true : undefined}
              {...register('japanese_text')}
            />
            {errors.japanese_text && (
              <p className="mt-1 text-sm text-red-700">{errors.japanese_text.message}</p>
            )}
          </div>

          <div>
            <label htmlFor="note" className="mb-1 block text-sm font-medium">
              メモ
            </label>
            <input id="note" className={inputClass} {...register('note')} />
          </div>

          <fieldset>
            <legend className="mb-1 text-sm font-medium">タグ</legend>
            <TagPicker value={tagIds} onChange={setTagIds} />
          </fieldset>

          <button
            type="button"
            onClick={handleSuggest}
            disabled={suggest.isPending}
            className="rounded-full border border-accent px-4 py-2 font-medium text-accent hover:bg-accent-soft disabled:opacity-50"
          >
            {suggest.isPending ? '提案を生成中…' : 'AIに提案してもらう'}
          </button>
        </div>

        {error && (
          <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
            {error.message}
          </p>
        )}

        {suggest.data && suggest.data.duplicate_candidates.length > 0 && (
          <div role="status" className="rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-900">
            すでに似た登録があります:{' '}
            {suggest.data.duplicate_candidates.map((c, i) => (
              <span key={c.entry_id}>
                {i > 0 && '、'}
                <Link to={`/entries/${c.entry_id}`} className="underline">
                  {c.japanese_text}
                </Link>
              </span>
            ))}
          </div>
        )}

        {suggest.data && (
          <section aria-label="AIの提案" className="space-y-2">
            <h3 className="text-sm font-medium text-ink-soft">以下の表現がすべて登録されます</h3>
            <SuggestionList suggestions={suggest.data.expressions} />
          </section>
        )}

        <div className="flex flex-wrap gap-3 rounded-lg bg-white p-4 shadow-sm">
          <div className="min-w-0 flex-1 basis-60">
            <label htmlFor="english_text" className="mb-1 block text-sm font-medium">
              自分で書いた英語（任意）
            </label>
            <input id="english_text" className={inputClass} {...register('english_text')} />
          </div>
          <div>
            <label htmlFor="formality" className="mb-1 block text-sm font-medium">
              フォーマル度
            </label>
            <select id="formality" className={inputClass} {...register('formality')}>
              <option value="casual">casual</option>
              <option value="neutral">neutral</option>
              <option value="formal">formal</option>
              <option value="slang">slang</option>
            </select>
          </div>
        </div>

        {missingExpression && (
          <p className="text-sm text-red-700">AIに提案してもらうか、英語を入力してください</p>
        )}

        <button
          type="submit"
          disabled={checkDuplicates.isPending || create.isPending}
          className="rounded-full bg-accent px-4 py-2 font-medium text-white hover:bg-accent-strong disabled:opacity-50"
        >
          登録する
        </button>
      </form>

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
