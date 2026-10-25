import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { getVocabOverview, listVocab, type ListVocabParams } from '../api/vocab'
import { ErrorAlert, PageHeader } from '../components/TileGrid'
import { CEFR_LEVELS, type Cefr, type VocabKind, type VocabOverview } from '../types/vocab'

const PAGE_SIZE = 50

function parseFilters(params: URLSearchParams): ListVocabParams {
  const kind = params.get('kind')
  const cefr = params.get('cefr')
  return {
    kind: kind === 'word' || kind === 'idiom' ? (kind as VocabKind) : undefined,
    cefr:
      cefr === 'none' || CEFR_LEVELS.includes(cefr as Cefr) ? (cefr as Cefr | 'none') : undefined,
    tagId: Number(params.get('tag_id')) || undefined,
  }
}

function titleOf(filters: ListVocabParams, overview: VocabOverview | undefined): string {
  if (filters.tagId !== undefined) {
    return overview?.tags.find((t) => t.id === filters.tagId)?.name ?? 'シーン'
  }
  if (filters.cefr === 'none') return 'レベル未判定'
  if (filters.cefr) return `CEFR ${filters.cefr}`
  if (filters.kind === 'idiom') return '熟語・句動詞'
  return 'すべての単語'
}

function backOf(filters: ListVocabParams) {
  if (filters.tagId !== undefined) return { to: '/vocab/scenes', label: 'シーン別' }
  if (filters.cefr) return { to: '/vocab/cefr', label: 'CEFR別' }
  return { to: '/', label: 'ホーム' }
}

export function CefrBadge({ cefr }: { cefr: Cefr | null }) {
  return (
    <span
      className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-bold ${
        cefr ? 'bg-accent-soft text-accent-strong' : 'bg-line-soft text-muted'
      }`}
    >
      {cefr ?? '未判定'}
    </span>
  )
}

export function VocabListPage() {
  const [searchParams] = useSearchParams()
  const filters = parseFilters(searchParams)
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(1)

  const overview = useQuery({ queryKey: ['vocab-overview'], queryFn: getVocabOverview })
  const params = { ...filters, query, page, pageSize: PAGE_SIZE }
  const list = useQuery({
    queryKey: ['vocab', params],
    queryFn: () => listVocab(params),
    placeholderData: keepPreviousData,
  })
  const lastPage = list.data ? Math.max(1, Math.ceil(list.data.total / PAGE_SIZE)) : 1

  return (
    <div className="space-y-4">
      <PageHeader title={titleOf(filters, overview.data)} back={backOf(filters)} />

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
    </div>
  )
}
