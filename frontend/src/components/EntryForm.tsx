import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import type { EntryCreate } from '../types/entry'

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

function toEntryCreate(values: FormValues): EntryCreate {
  return {
    type: values.type,
    japanese_text: values.japanese_text,
    note: values.note || null,
    expressions: values.english_text
      ? [{ english_text: values.english_text, formality: values.formality, source: 'manual' }]
      : [],
  }
}

interface EntryFormProps {
  onSubmit: (data: EntryCreate) => Promise<unknown>
}

const inputClass =
  'w-full rounded-md border border-stone-300 bg-white px-3 py-2 focus:border-emerald-600 focus:outline-none'

export function EntryForm({ onSubmit }: EntryFormProps) {
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({ resolver: zodResolver(schema), defaultValues: DEFAULT_VALUES })

  const submit = handleSubmit(async (values) => {
    try {
      await onSubmit(toEntryCreate(values))
    } catch {
      return // keep the input so the user can retry; the parent displays the error
    }
    reset(DEFAULT_VALUES)
  })

  return (
    <form onSubmit={submit} noValidate className="space-y-3 rounded-lg bg-white p-4 shadow-sm">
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

      <div className="flex flex-wrap gap-3">
        <div className="min-w-0 flex-1 basis-60">
          <label htmlFor="english_text" className="mb-1 block text-sm font-medium">
            英語表現（任意）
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

      <button
        type="submit"
        disabled={isSubmitting}
        className="rounded-md bg-emerald-700 px-4 py-2 font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
      >
        登録する
      </button>
    </form>
  )
}
