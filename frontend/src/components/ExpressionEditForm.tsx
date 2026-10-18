import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import type { Expression, ExpressionUpdate } from '../types/entry'

const schema = z.object({
  english_text: z.string().trim().min(1, '英語を入力してください'),
  formality: z.enum(['casual', 'neutral', 'formal', 'slang']),
  nuance: z.string().trim(),
})

type FormValues = z.infer<typeof schema>

interface ExpressionEditFormProps {
  /** Omit to add a new expression. */
  expression?: Expression
  busy?: boolean
  onSave: (data: ExpressionUpdate) => void
  onCancel: () => void
}

const inputClass =
  'w-full rounded-md border border-stone-300 bg-white px-3 py-2 focus:border-emerald-600 focus:outline-none'

export function ExpressionEditForm({
  expression,
  busy = false,
  onSave,
  onCancel,
}: ExpressionEditFormProps) {
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      english_text: expression?.english_text ?? '',
      formality: expression?.formality ?? 'casual',
      nuance: expression?.nuance ?? '',
    },
  })
  const prefix = expression ? `expression-${expression.id}` : 'new-expression'

  const submit = handleSubmit((values) =>
    onSave({
      english_text: values.english_text,
      formality: values.formality,
      nuance: values.nuance || null,
    }),
  )

  return (
    <form onSubmit={submit} noValidate className="space-y-3">
      <div className="flex flex-wrap gap-3">
        <div className="min-w-0 flex-1 basis-60">
          <label htmlFor={`${prefix}-english`} className="mb-1 block text-sm font-medium">
            英語
          </label>
          <input
            id={`${prefix}-english`}
            className={inputClass}
            aria-invalid={errors.english_text ? true : undefined}
            {...register('english_text')}
          />
          {errors.english_text && (
            <p className="mt-1 text-sm text-red-700">{errors.english_text.message}</p>
          )}
        </div>
        <div>
          <label htmlFor={`${prefix}-formality`} className="mb-1 block text-sm font-medium">
            フォーマル度
          </label>
          <select id={`${prefix}-formality`} className={inputClass} {...register('formality')}>
            <option value="casual">casual</option>
            <option value="neutral">neutral</option>
            <option value="formal">formal</option>
            <option value="slang">slang</option>
          </select>
        </div>
      </div>
      <div>
        <label htmlFor={`${prefix}-nuance`} className="mb-1 block text-sm font-medium">
          ニュアンス
        </label>
        <textarea id={`${prefix}-nuance`} rows={2} className={inputClass} {...register('nuance')} />
      </div>
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={busy}
          className="rounded-md bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
        >
          保存
        </button>
        <button
          type="button"
          onClick={onCancel}
          className="rounded-md px-4 py-2 text-sm text-stone-600 hover:bg-stone-100"
        >
          キャンセル
        </button>
      </div>
    </form>
  )
}
