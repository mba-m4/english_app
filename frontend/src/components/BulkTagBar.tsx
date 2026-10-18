import { useState } from 'react'
import type { Tag } from '../types/entry'

interface BulkTagBarProps {
  tags: Tag[]
  selectedCount: number
  pending: boolean
  onAdd: (tagId: number) => void
  onRemove: (tagId: number) => void
  onSelectAll: () => void
  onCancel: () => void
}

const buttonClass =
  'rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm hover:bg-stone-50 disabled:opacity-50'

export function BulkTagBar({
  tags,
  selectedCount,
  pending,
  onAdd,
  onRemove,
  onSelectAll,
  onCancel,
}: BulkTagBarProps) {
  const [tagId, setTagId] = useState<number>()
  const disabled = pending || selectedCount === 0 || tagId === undefined

  return (
    <div className="flex flex-wrap items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2">
      <span className="text-sm text-emerald-900">{selectedCount}件選択中</span>
      <button type="button" onClick={onSelectAll} className={buttonClass}>
        表示中をすべて選択
      </button>
      <select
        aria-label="付け外しするタグ"
        value={tagId ?? ''}
        onChange={(e) => setTagId(e.target.value ? Number(e.target.value) : undefined)}
        className="rounded-md border border-stone-300 bg-white px-2 py-1.5 text-sm"
      >
        <option value="">タグを選ぶ</option>
        {tags.map((tag) => (
          <option key={tag.id} value={tag.id}>
            {tag.name}
          </option>
        ))}
      </select>
      <button
        type="button"
        disabled={disabled}
        onClick={() => tagId !== undefined && onAdd(tagId)}
        className={buttonClass}
      >
        タグを付ける
      </button>
      <button
        type="button"
        disabled={disabled}
        onClick={() => tagId !== undefined && onRemove(tagId)}
        className={buttonClass}
      >
        タグを外す
      </button>
      <button type="button" onClick={onCancel} className={buttonClass}>
        選択をやめる
      </button>
    </div>
  )
}
