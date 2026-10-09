import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { createEntry, deleteEntry, listEntries } from '../api/entries'
import { EntryForm } from '../components/EntryForm'
import { EntryList } from '../components/EntryList'
import type { EntryCreate, EntrySummary } from '../types/entry'

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : '不明なエラーが発生しました'
}

export function EntriesPage() {
  const queryClient = useQueryClient()
  const [query, setQuery] = useState('')

  const entries = useQuery({
    queryKey: ['entries', { query }],
    queryFn: () => listEntries({ query }),
    placeholderData: keepPreviousData,
  })

  const invalidateEntries = () => queryClient.invalidateQueries({ queryKey: ['entries'] })
  const create = useMutation({
    mutationFn: (data: EntryCreate) => createEntry(data),
    onSuccess: invalidateEntries,
  })
  const remove = useMutation({
    mutationFn: (id: number) => deleteEntry(id),
    onSuccess: invalidateEntries,
  })

  const handleDelete = (id: number) => {
    const target = entries.data?.items.find((e: EntrySummary) => e.id === id)
    if (window.confirm(`「${target?.japanese_text ?? ''}」を削除しますか？`)) {
      remove.mutate(id)
    }
  }

  const mutationError = create.error ?? remove.error

  return (
    <div className="space-y-6">
      <section aria-label="新規登録">
        <EntryForm onSubmit={create.mutateAsync} />
      </section>

      {mutationError && (
        <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
          {errorMessage(mutationError)}
        </p>
      )}

      <section aria-label="登録一覧" className="space-y-3">
        <div className="flex items-center gap-3">
          <input
            type="search"
            aria-label="検索"
            placeholder="日本語・英語で検索"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="min-w-0 flex-1 rounded-md border border-stone-300 bg-white px-3 py-2"
          />
          {entries.data && (
            <span className="shrink-0 text-sm text-stone-500">{entries.data.total}件</span>
          )}
        </div>

        {entries.isError ? (
          <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
            一覧を取得できませんでした: {errorMessage(entries.error)}
          </p>
        ) : entries.data ? (
          <EntryList entries={entries.data.items} onDelete={handleDelete} />
        ) : (
          <p className="text-stone-500">読み込み中…</p>
        )}
      </section>
    </div>
  )
}
