import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { Link, useNavigate } from 'react-router'
import { z } from 'zod'
import { suggestExpressions } from '../api/ai'
import { createEntry } from '../api/entries'
import { SuggestionList } from '../components/SuggestionList'
import type { SuggestedExpression } from '../types/ai'
import type { EntryCreate, ExpressionCreate } from '../types/entry'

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

function fromSuggestion(s: SuggestedExpression): ExpressionCreate {
  return {
    english_text: s.english_text,
    formality: s.formality,
    nuance: s.nuance,
    source: 'ai',
    example_sentences: [
      { english_sentence: s.example_sentence, japanese_translation: s.example_translation },
    ],
  }
}

const inputClass =
  'w-full rounded-md border border-stone-300 bg-white px-3 py-2 focus:border-emerald-600 focus:outline-none'

export function NewEntryPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [selected, setSelected] = useState<number[]>([])
  const [missingExpression, setMissingExpression] = useState(false)

  const {
    register,
    handleSubmit,
    trigger,
    getValues,
    formState: { errors },
  } = useForm<FormValues>({ resolver: zodResolver(schema), defaultValues: DEFAULT_VALUES })

  const suggest = useMutation({
    mutationFn: (text: string) => suggestExpressions(text),
    onSuccess: () => setSelected([]),
  })
  const create = useMutation({
    mutationFn: (data: EntryCreate) => createEntry(data),
    onSuccess: (entry) => {
      queryClient.invalidateQueries({ queryKey: ['entries'] })
      navigate(`/entries/${entry.id}`)
    },
  })

  const handleSuggest = async () => {
    if (await trigger('japanese_text')) {
      suggest.mutate(getValues('japanese_text').trim())
    }
  }

  const toggle = (index: number) =>
    setSelected((prev) =>
      prev.includes(index) ? prev.filter((i) => i !== index) : [...prev, index],
    )

  const submit = handleSubmit((values) => {
    const suggestions = suggest.data?.expressions ?? []
    const adopted = [...selected].sort((a, b) => a - b).map((i) => fromSuggestion(suggestions[i]))
    const manual: ExpressionCreate[] = values.english_text
      ? [{ english_text: values.english_text, formality: values.formality, source: 'manual' }]
      : []
    const expressions = [...adopted, ...manual]
    setMissingExpression(expressions.length === 0)
    if (expressions.length === 0) return
    create.mutate({
      type: values.type,
      japanese_text: values.japanese_text,
      note: values.note || null,
      expressions,
    })
  })

  const error = suggest.error ?? create.error

  return (
    <div className="space-y-4">
      <Link to="/" className="text-sm text-emerald-800 hover:underline">
        ← 一覧へ戻る
      </Link>
      <h2 className="text-xl font-semibold">新規登録</h2>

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

          <button
            type="button"
            onClick={handleSuggest}
            disabled={suggest.isPending}
            className="rounded-md border border-emerald-700 px-4 py-2 font-medium text-emerald-800 hover:bg-emerald-50 disabled:opacity-50"
          >
            {suggest.isPending ? '提案を生成中…' : 'AIに提案してもらう'}
          </button>
        </div>

        {error && (
          <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
            {error.message}
          </p>
        )}

        {suggest.data && (
          <section aria-label="AIの提案" className="space-y-2">
            <h3 className="text-sm font-medium text-stone-700">
              採用したい表現にチェックしてください
            </h3>
            <SuggestionList
              suggestions={suggest.data.expressions}
              selected={selected}
              onToggle={toggle}
            />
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
          <p className="text-sm text-red-700">AIの候補を1つ以上選ぶか、英語を入力してください</p>
        )}

        <button
          type="submit"
          disabled={create.isPending}
          className="rounded-md bg-emerald-700 px-4 py-2 font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
        >
          登録する
        </button>
      </form>
    </div>
  )
}
