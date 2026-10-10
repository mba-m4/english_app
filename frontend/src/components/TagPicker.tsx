import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { createTag, listTags } from '../api/tags'

interface TagPickerProps {
  value: number[]
  onChange: (tagIds: number[]) => void
}

export function TagPicker({ value, onChange }: TagPickerProps) {
  const queryClient = useQueryClient()
  const [newName, setNewName] = useState('')
  const tags = useQuery({ queryKey: ['tags'], queryFn: listTags })
  const create = useMutation({
    mutationFn: (name: string) => createTag(name),
    onSuccess: (tag) => {
      queryClient.invalidateQueries({ queryKey: ['tags'] })
      onChange([...value, tag.id])
      setNewName('')
    },
  })

  const toggle = (id: number) =>
    onChange(value.includes(id) ? value.filter((v) => v !== id) : [...value, id])

  const add = () => {
    const name = newName.trim()
    if (!name) return
    const existing = tags.data?.find((t) => t.name === name)
    if (existing) {
      if (!value.includes(existing.id)) onChange([...value, existing.id])
      setNewName('')
    } else {
      create.mutate(name)
    }
  }

  return (
    <div className="space-y-2">
      {tags.data && tags.data.length > 0 && (
        <ul className="flex flex-wrap gap-2">
          {tags.data.map((tag) => {
            const selected = value.includes(tag.id)
            return (
              <li key={tag.id}>
                <button
                  type="button"
                  aria-pressed={selected}
                  onClick={() => toggle(tag.id)}
                  className={
                    selected
                      ? 'rounded-full border border-emerald-700 bg-emerald-700 px-3 py-1 text-sm text-white'
                      : 'rounded-full border border-stone-300 bg-white px-3 py-1 text-sm text-stone-700 hover:border-emerald-600'
                  }
                >
                  {tag.name}
                </button>
              </li>
            )
          })}
        </ul>
      )}
      <div className="flex gap-2">
        <label htmlFor="new-tag" className="sr-only">
          新しいタグ
        </label>
        <input
          id="new-tag"
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
          onKeyDown={(e) => {
            // Enter adds the tag instead of submitting the surrounding form.
            if (e.key === 'Enter') {
              e.preventDefault()
              add()
            }
          }}
          placeholder="新しいタグ"
          className="min-w-0 flex-1 rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm focus:border-emerald-600 focus:outline-none"
        />
        <button
          type="button"
          onClick={add}
          disabled={create.isPending}
          className="rounded-md border border-stone-300 px-3 py-1.5 text-sm hover:bg-stone-50 disabled:opacity-50"
        >
          タグを追加
        </button>
      </div>
      {create.error && <p className="text-sm text-red-700">{create.error.message}</p>}
    </div>
  )
}
