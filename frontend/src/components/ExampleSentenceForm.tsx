import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import type { ExampleSentenceInput } from '../types/entry'

const schema = z.object({
  english_sentence: z.string().trim().min(1, '英語の例文を入力してください'),
  japanese_translation: z.string().trim().min(1, '訳を入力してください'),
})

interface ExampleSentenceFormProps {
  idPrefix: string
  initial?: ExampleSentenceInput
  busy?: boolean
  onSave: (data: ExampleSentenceInput) => void
  onCancel: () => void
}

const inputClass =
  'w-full rounded-xl border border-line bg-white px-3 py-2 text-sm focus:border-accent focus:outline-none'

export function ExampleSentenceForm({
  idPrefix,
  initial,
  busy = false,
  onSave,
  onCancel,
}: ExampleSentenceFormProps) {
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ExampleSentenceInput>({
    resolver: zodResolver(schema),
    defaultValues: initial ?? { english_sentence: '', japanese_translation: '' },
  })

  return (
    <form onSubmit={handleSubmit((values) => onSave(values))} noValidate className="space-y-2">
      <div>
        <label htmlFor={`${idPrefix}-english`} className="mb-1 block text-sm font-medium">
          例文（英語）
        </label>
        <input
          id={`${idPrefix}-english`}
          className={inputClass}
          aria-invalid={errors.english_sentence ? true : undefined}
          {...register('english_sentence')}
        />
        {errors.english_sentence && (
          <p className="mt-1 text-sm text-red-700">{errors.english_sentence.message}</p>
        )}
      </div>
      <div>
        <label htmlFor={`${idPrefix}-japanese`} className="mb-1 block text-sm font-medium">
          例文の訳
        </label>
        <input
          id={`${idPrefix}-japanese`}
          className={inputClass}
          aria-invalid={errors.japanese_translation ? true : undefined}
          {...register('japanese_translation')}
        />
        {errors.japanese_translation && (
          <p className="mt-1 text-sm text-red-700">{errors.japanese_translation.message}</p>
        )}
      </div>
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={busy}
          className="rounded-full bg-accent px-3 py-1.5 text-sm font-medium text-white hover:bg-accent-strong disabled:opacity-50"
        >
          保存
        </button>
        <button
          type="button"
          onClick={onCancel}
          className="rounded-xl px-3 py-1.5 text-sm text-muted hover:bg-line-soft"
        >
          キャンセル
        </button>
      </div>
    </form>
  )
}
