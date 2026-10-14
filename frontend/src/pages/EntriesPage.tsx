import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { deleteEntry, listEntries } from '../api/entries'
import { listTags } from '../api/tags'
import { EntryList } from '../components/EntryList'
import type { AddedWithin, EntrySort, EntrySummary, EntryType } from '../types/entry'

const selectClass = 'rounded-md border border-stone-300 bg-white px-2 py-1.5 text-sm'

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : '不明なエラーが発生しました'
}

export function EntriesPage() {
  const queryClient = useQueryClient()
  const [query, setQuery] = useState('')
  const [searchParams, setSearchParams] = useSearchParams()
  const tagId = Number(searchParams.get('tag_id')) || undefined
  const setTagId = (id: number | undefined) =>
    setSearchParams(
      (params) => {
        if (id === undefined) params.delete('tag_id')
        else params.set('tag_id', String(id))
        return params
      },
      { replace: true },
    )
  const [sort, setSort] = useState<EntrySort>('newest')
  const [added, setAdded] = useState<AddedWithin>()
  const [type, setType] = useState<EntryType>()

  const entries = useQuery({
    queryKey: ['entries', { query, tagId, sort, added, type }],
    queryFn: () => listEntries({ query, tagId, sort, added, type }),
    placeholderData: keepPreviousData,
  })
  const tags = useQuery({ queryKey: ['tags'], queryFn: listTags })

  const invalidateEntries = () => queryClient.invalidateQueries({ queryKey: ['entries'] })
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

  return (
    <div className="space-y-6">
      {remove.error && (
        <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
          {errorMessage(remove.error)}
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

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="並び順"
            value={sort}
            onChange={(e) => setSort(e.target.value as EntrySort)}
            className={selectClass}
          >
            <option value="newest">新しい順</option>
            <option value="oldest">古い順</option>
          </select>
          <select
            aria-label="追加日"
            value={added ?? ''}
            onChange={(e) => setAdded((e.target.value || undefined) as AddedWithin | undefined)}
            className={selectClass}
          >
            <option value="">いつでも</option>
            <option value="today">今日</option>
            <option value="week">7日以内</option>
          </select>
          <select
            aria-label="種類"
            value={type ?? ''}
            onChange={(e) => setType((e.target.value || undefined) as EntryType | undefined)}
            className={selectClass}
          >
            <option value="">単語・フレーズ</option>
            <option value="phrase">フレーズ</option>
            <option value="word">単語</option>
          </select>
          {tags.data && tags.data.length > 0 && (
            <select
              aria-label="タグで絞り込み"
              value={tagId ?? ''}
              onChange={(e) => setTagId(e.target.value ? Number(e.target.value) : undefined)}
              className={selectClass}
            >
              <option value="">すべてのタグ</option>
              {tags.data.map((tag) => (
                <option key={tag.id} value={tag.id}>
                  {tag.name}
                </option>
              ))}
            </select>
          )}
        </div>

        {entries.isError ? (
          <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
            一覧を取得できませんでした: {errorMessage(entries.error)}
          </p>
        ) : entries.data ? (
          <EntryList
            entries={entries.data.items}
            onDelete={handleDelete}
            filtered={Boolean(query || tagId || added || type)}
          />
        ) : (
          <p className="text-stone-500">読み込み中…</p>
        )}
      </section>
    </div>
  )
}
