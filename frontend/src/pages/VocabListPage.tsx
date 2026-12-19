import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { getVocabOverview, listVocab } from '../api/vocab'
import { CefrBadge } from '../components/CefrBadge'
import { ErrorAlert, PageHeader } from '../components/TileGrid'
import { WordBoard } from '../components/WordBoard'
import { ADDED_LABELS, parseSlice, sliceQuery, sliceTitle } from '../lib/slice'
import type { StudySlice } from '../types/study'

const PAGE_SIZE = 50

function backOf(filters: StudySlice) {
  if (filters.tagId !== undefined) return { to: '/vocab/scenes', label: 'シーン別' }
  if (filters.cefr) return { to: '/vocab/cefr', label: 'CEFR別' }
  return { to: '/words', label: '単語帳' }
}

function WordList({ slice }: { slice: StudySlice }) {
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(1)
  const params = { ...slice, query, page, pageSize: PAGE_SIZE }
  const list = useQuery({
    queryKey: ['vocab', params],
    queryFn: () => listVocab(params),
    placeholderData: keepPreviousData,
  })
  const lastPage = list.data ? Math.max(1, Math.ceil(list.data.total / PAGE_SIZE)) : 1

  return (
    <>
      <input
        type="search"
        aria-label="単語を検索"
        placeholder="英語か意味で検索"
        value={query}
        onChange={(e) => {
          setQuery(e.target.value)
          setPage(1)
        }}
        className="w-full rounded-full border border-line px-4 py-2.5"
      />

      {list.isError ? (
        <ErrorAlert error={list.error} />
      ) : !list.data ? (
        <p className="text-muted">読み込み中…</p>
      ) : list.data.items.length === 0 ? (
        <p className="text-muted">まだ単語がありません。</p>
      ) : (
        <>
          <p className="text-sm text-muted">{list.data.total}件</p>
          <ul className="divide-y divide-line-soft border-y border-line">
            {list.data.items.map((item) => (
              <li key={item.id}>
                <Link
                  to={`/vocab/${item.id}`}
                  className="flex items-center gap-3 py-3 hover:text-accent"
                >
                  <span className="min-w-0 flex-1">
                    <span className="block font-serif text-lg break-words">{item.headword}</span>
                    <span className="block text-sm break-words text-muted">
                      {item.meanings.length > 0 ? item.meanings.join('・') : '意味は未登録'}
                    </span>
                  </span>
                  <CefrBadge cefr={item.cefr} />
                </Link>
              </li>
            ))}
          </ul>
          {lastPage > 1 && (
            <div className="flex items-center justify-between text-sm">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage(page - 1)}
                className="rounded-full border border-line px-4 py-1.5 disabled:opacity-40"
              >
                前へ
              </button>
              <span className="text-muted tabular-nums">
                {page} / {lastPage}
              </span>
              <button
                type="button"
                disabled={page >= lastPage}
                onClick={() => setPage(page + 1)}
                className="rounded-full border border-line px-4 py-1.5 disabled:opacity-40"
              >
                次へ
              </button>
            </div>
          )}
        </>
      )}
    </>
  )
}

/** 今日 / 7日以内 switch, plus the phrases those words were registered from. */
function AddedNav({ slice, listView }: { slice: StudySlice; listView: boolean }) {
  const periods = Object.keys(ADDED_LABELS) as (keyof typeof ADDED_LABELS)[]
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 text-sm">
      <nav aria-label="期間" className="flex rounded-full bg-line-soft p-1">
        {periods.map((added) => {
          const query = sliceQuery({ ...slice, added })
          return (
            <Link
              key={added}
              to={`/vocab?${query}${listView ? '&view=list' : ''}`}
              replace
              aria-current={slice.added === added ? 'page' : undefined}
              className={`rounded-full px-4 py-1.5 ${
                slice.added === added ? 'bg-white font-bold shadow-sm' : 'text-muted hover:text-ink'
              }`}
            >
              {ADDED_LABELS[added]}
            </Link>
          )
        })}
      </nav>
      <Link to={`/entries?added=${slice.added}`} className="text-accent hover:underline">
        {ADDED_LABELS[slice.added!]}翻訳したフレーズ →
      </Link>
    </div>
  )
}

export function VocabListPage() {
  const [searchParams] = useSearchParams()
  const slice = parseSlice(searchParams)
  const listView = searchParams.get('view') === 'list'
  const overview = useQuery({ queryKey: ['vocab-overview'], queryFn: getVocabOverview })
  const tagName = overview.data?.tags.find((t) => t.id === slice.tagId)?.name
  const query = sliceQuery(slice)
  const views = [
    { label: 'ボード', to: `/vocab?${query}`, active: !listView },
    { label: '一覧', to: `/vocab?${query ? `${query}&` : ''}view=list`, active: listView },
  ]

  return (
    <div className="space-y-4">
      <PageHeader title={sliceTitle(slice, tagName)} back={backOf(slice)} />

      <div className="flex items-center justify-between gap-3">
        <nav aria-label="表示" className="flex rounded-full bg-line-soft p-1 text-sm">
          {views.map((view) => (
            <Link
              key={view.label}
              to={view.to}
              replace
              aria-current={view.active ? 'page' : undefined}
              className={`rounded-full px-4 py-1.5 ${
                view.active ? 'bg-white font-bold shadow-sm' : 'text-muted hover:text-ink'
              }`}
            >
              {view.label}
            </Link>
          ))}
        </nav>
        <Link
          to={query ? `/study?${query}` : '/study'}
          className="rounded-full bg-accent px-4 py-2 text-sm font-bold text-white hover:bg-accent-strong"
        >
          この単語を学習する
        </Link>
      </div>

      {slice.added && <AddedNav slice={slice} listView={listView} />}

      {listView ? <WordList slice={slice} /> : <WordBoard key={query} slice={slice} />}
    </div>
  )
}
