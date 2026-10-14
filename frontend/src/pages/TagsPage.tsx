import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { createTag, deleteTag, listTags, updateTag } from '../api/tags'
import type { TagWithCount } from '../types/entry'

const inputClass =
  'min-w-0 flex-1 rounded-md border border-stone-300 bg-white px-3 py-2 focus:border-emerald-600 focus:outline-none'

function useInvalidateTagged() {
  const queryClient = useQueryClient()
  // Tag names and counts also show up in entry lists, entry details and study scopes.
  return () =>
    Promise.all(
      ['tags', 'entries', 'entry', 'study-overview'].map((key) =>
        queryClient.invalidateQueries({ queryKey: [key] }),
      ),
    )
}

export function TagsPage() {
  const tags = useQuery({ queryKey: ['tags'], queryFn: listTags })
  const invalidate = useInvalidateTagged()
  const [name, setName] = useState('')
  const create = useMutation({
    mutationFn: (tagName: string) => createTag(tagName),
    onSuccess: () => {
      setName('')
      return invalidate()
    },
  })
  const remove = useMutation({
    mutationFn: (id: number) => deleteTag(id),
    onSuccess: invalidate,
  })

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (name.trim()) create.mutate(name.trim())
  }

  const handleDelete = (tag: TagWithCount) => {
    if (
      window.confirm(
        `タグ「${tag.name}」を削除しますか？付いているフレーズは削除されません（タグだけ外れます）。`,
      )
    ) {
      remove.mutate(tag.id)
    }
  }

  const error = create.error ?? remove.error

  return (
    <div className="space-y-6">
      <h2 className="text-xl font-semibold">タグ</h2>

      <form onSubmit={submit} className="flex gap-2">
        <input
          aria-label="新しいタグ"
          placeholder="新しいタグ名"
          value={name}
          onChange={(e) => setName(e.target.value)}
          className={inputClass}
        />
        <button
          type="submit"
          disabled={create.isPending || !name.trim()}
          className="shrink-0 rounded-md bg-emerald-700 px-4 py-2 font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
        >
          追加
        </button>
      </form>

      {error && (
        <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
          {error.message}
        </p>
      )}

      {tags.isError ? (
        <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
          {tags.error.message}
        </p>
      ) : !tags.data ? (
        <p className="text-stone-500">読み込み中…</p>
      ) : tags.data.length === 0 ? (
        <p className="rounded-lg border border-dashed border-stone-300 p-8 text-center text-stone-500">
          まだタグがありません。「仕事」「感情」などジャンルごとに作ると整理しやすくなります。
        </p>
      ) : (
        <ul className="space-y-2">
          {tags.data.map((tag) => (
            <TagRow
              key={tag.id}
              tag={tag}
              onDelete={() => handleDelete(tag)}
              deleting={remove.isPending}
            />
          ))}
        </ul>
      )}
    </div>
  )
}

interface TagRowProps {
  tag: TagWithCount
  onDelete: () => void
  deleting: boolean
}

function TagRow({ tag, onDelete, deleting }: TagRowProps) {
  const invalidate = useInvalidateTagged()
  const [editing, setEditing] = useState(false)
  const [name, setName] = useState(tag.name)
  const rename = useMutation({
    mutationFn: (newName: string) => updateTag(tag.id, { name: newName }),
    onSuccess: async () => {
      setEditing(false)
      await invalidate()
    },
  })

  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (name.trim()) rename.mutate(name.trim())
  }

  return (
    <li className="rounded-lg border border-stone-200 bg-white px-4 py-3">
      {editing ? (
        <form onSubmit={submit} className="space-y-2">
          <div className="flex gap-2">
            <input
              aria-label={`「${tag.name}」の新しい名前`}
              value={name}
              onChange={(e) => setName(e.target.value)}
              className={inputClass}
              autoFocus
            />
            <button
              type="submit"
              disabled={rename.isPending || !name.trim()}
              className="shrink-0 rounded-md bg-emerald-700 px-3 py-2 text-sm font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
            >
              保存
            </button>
            <button
              type="button"
              onClick={() => {
                setEditing(false)
                setName(tag.name)
                rename.reset()
              }}
              className="shrink-0 rounded-md px-3 py-2 text-sm text-stone-600 hover:bg-stone-100"
            >
              キャンセル
            </button>
          </div>
          {rename.error && (
            <p role="alert" className="text-sm text-red-700">
              {rename.error.message}
            </p>
          )}
        </form>
      ) : (
        <div className="flex items-center gap-3">
          <Link
            to={`/?tag_id=${tag.id}`}
            aria-label={`${tag.name} ${tag.entry_count}件`}
            className="flex min-w-0 flex-1 items-baseline gap-2 hover:text-emerald-800 hover:underline"
          >
            <span className="break-words">{tag.name}</span>
            <span className="shrink-0 text-sm text-stone-500">{tag.entry_count}件</span>
          </Link>
          <button
            type="button"
            onClick={() => setEditing(true)}
            className="shrink-0 rounded px-2 py-1 text-sm text-stone-600 hover:bg-stone-100"
          >
            名前を変更
          </button>
          <button
            type="button"
            disabled={deleting}
            onClick={onDelete}
            className="shrink-0 rounded px-2 py-1 text-sm text-stone-500 hover:bg-red-50 hover:text-red-700 disabled:opacity-50"
          >
            削除
          </button>
        </div>
      )}
    </li>
  )
}
