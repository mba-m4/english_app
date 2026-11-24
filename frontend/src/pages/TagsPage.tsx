import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { Link } from 'react-router'
import { createTag, deleteTag, listTags, updateTag } from '../api/tags'
import { PageHeader } from '../components/TileGrid'
import type { TagWithCount } from '../types/entry'

const inputClass =
  'min-w-0 flex-1 rounded-xl border border-line bg-white px-3 py-2 focus:border-accent focus:outline-none'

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
        `タグ「${tag.name}」を削除しますか？付いている単語やフレーズは削除されません（タグだけ外れます）。`,
      )
    ) {
      remove.mutate(tag.id)
    }
  }

  const error = create.error ?? remove.error

  return (
    <div className="space-y-6">
      <PageHeader title="タグ" back={{ to: '/settings', label: '設定' }} />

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
          className="shrink-0 rounded-full bg-accent px-4 py-2 font-medium text-white hover:bg-accent-strong disabled:opacity-50"
        >
          追加
        </button>
      </form>

      {error && (
        <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
          {error.message}
        </p>
      )}

      {tags.isError ? (
        <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
          {tags.error.message}
        </p>
      ) : !tags.data ? (
        <p className="text-muted">読み込み中…</p>
      ) : tags.data.length === 0 ? (
        <p className="rounded-lg border border-dashed border-line p-8 text-center text-muted">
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
    <li className="rounded-lg border border-line bg-white px-4 py-3">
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
              className="shrink-0 rounded-full bg-accent px-3 py-2 text-sm font-medium text-white hover:bg-accent-strong disabled:opacity-50"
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
              className="shrink-0 rounded-xl px-3 py-2 text-sm text-muted hover:bg-line-soft"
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
            to={`/vocab?tag_id=${tag.id}`}
            aria-label={`${tag.name} ${tag.vocab_count}語`}
            className="flex min-w-0 flex-1 items-baseline gap-2 hover:text-accent hover:underline"
          >
            <span className="break-words">{tag.name}</span>
            <span className="shrink-0 text-sm text-muted">{tag.vocab_count}語</span>
          </Link>
          <button
            type="button"
            onClick={() => setEditing(true)}
            className="shrink-0 rounded px-2 py-1 text-sm text-muted hover:bg-line-soft"
          >
            名前を変更
          </button>
          <button
            type="button"
            disabled={deleting}
            onClick={onDelete}
            className="shrink-0 rounded px-2 py-1 text-sm text-muted hover:bg-red-50 hover:text-red-700 disabled:opacity-50"
          >
            削除
          </button>
        </div>
      )}
    </li>
  )
}
