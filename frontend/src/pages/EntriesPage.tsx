import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { deleteEntry, listEntries } from '../api/entries'
import { getStudyBoard, getStudyOverview } from '../api/study'
import { addTagToEntries, listTags, removeTagFromEntries } from '../api/tags'
import { BulkTagBar } from '../components/BulkTagBar'
import { PlusIcon } from '../components/icons'
import type { Recall } from '../lib/recall'
import { EntryList } from '../components/EntryList'
import type { AddedWithin, EntrySort, EntrySummary, EntryType } from '../types/entry'

const selectClass = 'rounded-full border border-line bg-white px-3 py-1.5 text-sm'

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : '不明なエラーが発生しました'
}

const KINDS = [
  { label: 'すべて', to: '/', type: undefined },
  { label: 'フレーズ', to: '/?type=phrase', type: 'phrase' },
  { label: '単語', to: '/?type=word', type: 'word' },
] as const

function KindTabs({ current }: { current: EntryType | undefined }) {
  return (
    <nav aria-label="種類" className="flex gap-6 border-b border-line">
      {KINDS.map((kind) => {
        const active = current === kind.type
        return (
          <Link
            key={kind.label}
            to={kind.to}
            aria-current={active ? 'page' : undefined}
            className={`-mb-px border-b-[3px] pt-2 pb-3 text-base ${
              active
                ? 'border-ink font-bold text-ink'
                : 'border-transparent text-muted hover:text-ink'
            }`}
          >
            {kind.label}
          </Link>
        )
      })}
    </nav>
  )
}

function parseEntryType(value: string | null): EntryType | undefined {
  return value === 'word' || value === 'phrase' ? value : undefined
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
  // The header's すべて／フレーズ／単語 tabs set ?type=.
  const type = parseEntryType(searchParams.get('type'))
  const [sort, setSort] = useState<EntrySort>('newest')
  const [added, setAdded] = useState<AddedWithin>()

  const entries = useQuery({
    queryKey: ['entries', { query, tagId, sort, added, type }],
    queryFn: () => listEntries({ query, tagId, sort, added, type }),
    placeholderData: keepPreviousData,
  })
  const tags = useQuery({ queryKey: ['tags'], queryFn: listTags })
  const overview = useQuery({
    queryKey: ['study-overview', undefined],
    queryFn: () => getStudyOverview(),
  })
  const dueCount = overview.data?.due_count ?? 0
  const board = useQuery({ queryKey: ['study-board', {}], queryFn: () => getStudyBoard() })
  const recall = useMemo(() => {
    const byEntry = new Map<number, Recall>()
    for (const [column, cards] of Object.entries(board.data?.columns ?? {})) {
      for (const card of cards) {
        byEntry.set(card.entry_id, {
          column: column as Recall['column'],
          retention: card.retention,
        })
      }
    }
    return byEntry
  }, [board.data])

  const invalidateEntries = () => queryClient.invalidateQueries({ queryKey: ['entries'] })
  const remove = useMutation({
    mutationFn: (id: number) => deleteEntry(id),
    onSuccess: invalidateEntries,
  })

  const [selectedIds, setSelectedIds] = useState<Set<number>>()
  const [bulkMessage, setBulkMessage] = useState<string>()
  const bulkTag = useMutation({
    mutationFn: ({ tagId, mode }: { tagId: number; mode: 'add' | 'remove' }) => {
      const ids = [...(selectedIds ?? [])]
      return mode === 'add' ? addTagToEntries(tagId, ids) : removeTagFromEntries(tagId, ids)
    },
    onMutate: () => setBulkMessage(undefined),
    onSuccess: (tag, { mode }) => {
      const count = selectedIds?.size ?? 0
      setBulkMessage(
        mode === 'add'
          ? `${count}件に「${tag.name}」を付けました`
          : `${count}件から「${tag.name}」を外しました`,
      )
      setSelectedIds(new Set())
      void invalidateEntries()
      void queryClient.invalidateQueries({ queryKey: ['tags'] })
    },
  })
  const toggleSelected = (id: number) =>
    setSelectedIds((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  const stopSelecting = () => {
    setSelectedIds(undefined)
    setBulkMessage(undefined)
    bulkTag.reset()
  }

  const handleDelete = (id: number) => {
    const target = entries.data?.items.find((e: EntrySummary) => e.id === id)
    if (window.confirm(`「${target?.japanese_text ?? ''}」を削除しますか？`)) {
      remove.mutate(id)
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex items-center justify-between">
        <h1 className="text-[26px] font-bold tracking-wide">単語帳</h1>
        <Link to="/tags" className="text-sm text-accent hover:underline">
          タグを管理
        </Link>
      </header>
      {dueCount > 0 && (
        <div
          role="status"
          aria-label="復習のお知らせ"
          className="flex items-center gap-4 rounded-[20px] bg-accent px-5 py-4 text-white"
        >
          <p className="flex flex-1 flex-col">
            <span className="text-sm">今日の復習</span>
            <span className="text-3xl leading-tight font-bold">
              {dueCount}
              <span className="ml-1 text-[15px]">件</span>
            </span>
          </p>
          <Link
            to="/study"
            className="rounded-full bg-white px-5 py-3 text-[15px] font-bold text-accent hover:bg-accent-soft"
          >
            復習する
          </Link>
        </div>
      )}
      {bulkTag.error && (
        <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
          {errorMessage(bulkTag.error)}
        </p>
      )}
      {bulkMessage && (
        <p
          role="status"
          className="rounded-full bg-accent-soft px-3 py-2 text-sm text-accent-strong"
        >
          {bulkMessage}
        </p>
      )}
      {remove.error && (
        <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
          {errorMessage(remove.error)}
        </p>
      )}

      <KindTabs current={type} />

      <section aria-label="登録一覧" className="space-y-3">
        <div className="flex items-center gap-3">
          <input
            type="search"
            aria-label="検索"
            placeholder="日本語・英語で検索"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="min-w-0 flex-1 rounded-full border border-line bg-white px-4 py-2.5 focus:border-accent focus:outline-none"
          />
          {entries.data && (
            <span className="shrink-0 text-sm text-muted">{entries.data.total}件</span>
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
          {!selectedIds && tags.data && tags.data.length > 0 && (
            <button
              type="button"
              onClick={() => setSelectedIds(new Set())}
              className="rounded-xl border border-line bg-white px-3 py-1.5 text-sm hover:bg-line-soft"
            >
              まとめてタグ付け
            </button>
          )}
        </div>

        {selectedIds && (
          <BulkTagBar
            tags={tags.data ?? []}
            selectedCount={selectedIds.size}
            pending={bulkTag.isPending}
            onAdd={(tagId) => bulkTag.mutate({ tagId, mode: 'add' })}
            onRemove={(tagId) => bulkTag.mutate({ tagId, mode: 'remove' })}
            onSelectAll={() => setSelectedIds(new Set(entries.data?.items.map((e) => e.id)))}
            onCancel={stopSelecting}
          />
        )}

        {entries.isError ? (
          <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
            一覧を取得できませんでした: {errorMessage(entries.error)}
          </p>
        ) : entries.data ? (
          <EntryList
            entries={entries.data.items}
            onDelete={handleDelete}
            filtered={Boolean(query || tagId || added || type)}
            selectedIds={selectedIds}
            recall={recall}
            onToggleSelect={selectedIds && toggleSelected}
          />
        ) : (
          <p className="text-muted">読み込み中…</p>
        )}
      </section>

      <Link
        to="/new"
        aria-label="フレーズを登録"
        className="fixed right-5 bottom-24 z-20 flex h-13 items-center gap-1.5 rounded-full bg-ink pr-5 pl-4 font-bold text-white shadow-lg hover:bg-ink-soft"
      >
        <PlusIcon width={22} height={22} />
        登録
      </Link>
    </div>
  )
}
