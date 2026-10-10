import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import type { EntryDetail, EntryUpdate } from '../types/entry'
import { TagPicker } from './TagPicker'

const schema = z.object({
  type: z.enum(['word', 'phrase']),
  japanese_text: z.string().trim().min(1, '日本語を入力してください'),
  note: z.string().trim(),
})

type FormValues = z.infer<typeof schema>

interface EntryEditFormProps {
  entry: Pick<EntryDetail, 'type' | 'japanese_text' | 'note' | 'tags'>
  busy?: boolean
  onSave: (data: EntryUpdate) => void
  onCancel: () => void
}

const inputClass =
  'w-full rounded-md border border-stone-300 bg-white px-3 py-2 focus:border-emerald-600 focus:outline-none'

export function EntryEditForm({ entry, busy = false, onSave, onCancel }: EntryEditFormProps) {
  const [tagIds, setTagIds] = useState(() => entry.tags.map((t) => t.id))
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      type: entry.type,
      japanese_text: entry.japanese_text,
      note: entry.note ?? '',
    },
  })

  const submit = handleSubmit((values) =>
    onSave({
      type: values.type,
      japanese_text: values.japanese_text,
      note: values.note || null,
      tag_ids: tagIds,
    }),
  )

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
        <label htmlFor="edit-japanese_text" className="mb-1 block text-sm font-medium">
          日本語
        </label>
        <input
          id="edit-japanese_text"
          className={inputClass}
          aria-invalid={errors.japanese_text ? true : undefined}
          {...register('japanese_text')}
        />
        {errors.japanese_text && (
          <p className="mt-1 text-sm text-red-700">{errors.japanese_text.message}</p>
        )}
      </div>
      <div>
        <label htmlFor="edit-note" className="mb-1 block text-sm font-medium">
          メモ
        </label>
        <input id="edit-note" className={inputClass} {...register('note')} />
      </div>
      <fieldset>
        <legend className="mb-1 text-sm font-medium">タグ</legend>
        <TagPicker value={tagIds} onChange={setTagIds} />
      </fieldset>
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
