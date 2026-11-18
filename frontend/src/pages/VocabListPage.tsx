import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { getStudyBoard } from '../api/study'
import { getVocabOverview, listVocab } from '../api/vocab'
import { ErrorAlert, PageHeader } from '../components/TileGrid'
import { COLUMN_BG, COLUMN_LABELS } from '../lib/recall'
import { ADDED_LABELS, parseSlice, sliceQuery, sliceTitle } from '../lib/slice'
import type { BoardCard, BoardColumn, StudySlice } from '../types/study'
import type { Cefr } from '../types/vocab'

const PAGE_SIZE = 50

function backOf(filters: StudySlice) {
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

const COLUMNS: BoardColumn[] = ['not_yet', 'learning', 'remembered']

/** "2026-11-09" → "11/9" */
function monthDay(isoDate: string): string {
  const [, month, day] = isoDate.split('-').map(Number)
  return `${month}/${day}`
}

function BoardCardLink({ card, column }: { card: BoardCard; column: BoardColumn }) {
  const percent = card.retention === null ? null : Math.round(card.retention * 100)
  return (
    <li>
      <Link
        to={`/vocab/${card.vocab_id}`}
        className="block space-y-1.5 rounded-2xl border border-line bg-white px-3.5 py-3 hover:border-accent"
      >
        <span className="flex items-start gap-2">
          <span className="min-w-0 flex-1 font-serif text-[17px] break-words">{card.headword}</span>
          <CefrBadge cefr={card.cefr} />
        </span>
        <span className="block text-sm break-words text-muted">
          {card.meanings.length > 0 ? card.meanings.join('・') : '意味は未登録'}
        </span>
        {percent !== null && (
          <span className="flex items-center gap-2">
            <span
              role="meter"
              aria-label={`記憶 ${percent}%`}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={percent}
              className="h-1 flex-1 overflow-hidden rounded-full bg-line-soft"
            >
              <span
                className={`block h-full ${COLUMN_BG[column]}`}
                style={{ width: `${percent}%` }}
              />
            </span>
            {card.due_date && (
              <span className="text-[11px] text-muted tabular-nums">
                次の復習 {monthDay(card.due_date)}
              </span>
            )}
          </span>
        )}
      </Link>
    </li>
  )
}

function WordBoard({ slice }: { slice: StudySlice }) {
  const board = useQuery({
    queryKey: ['study-board', slice],
    queryFn: () => getStudyBoard(slice),
    placeholderData: keepPreviousData,
  })
  if (board.isError) return <ErrorAlert error={board.error} />
  if (!board.data) return <p className="text-muted">読み込み中…</p>
  const { columns } = board.data
  return (
    <>
      <div aria-hidden="true" className="flex h-2.5 gap-0.5 overflow-hidden rounded-full">
        {COLUMNS.map((column) => (
          <span
            key={column}
            className={COLUMN_BG[column]}
            style={{ flexGrow: columns[column].length }}
          />
        ))}
      </div>
      {/* On a phone the columns scroll sideways with the next one peeking in. */}
      <div className="-mx-5 flex snap-x snap-mandatory gap-3 overflow-x-auto px-5 pb-2 md:mx-0 md:grid md:grid-cols-3 md:overflow-visible md:px-0">
        {COLUMNS.map((column) => (
          <section
            key={column}
            aria-label={COLUMN_LABELS[column]}
            className="w-[78%] shrink-0 snap-start space-y-2.5 rounded-2xl bg-paper-dim p-3 md:w-auto"
          >
            <h3 className="flex items-center gap-2 text-[15px] font-bold">
              <span aria-hidden="true" className={`size-2.5 rounded-full ${COLUMN_BG[column]}`} />
              {COLUMN_LABELS[column]}
              <span className="text-[13px] font-normal text-muted">{columns[column].length}件</span>
            </h3>
            <ul className="space-y-2">
              {columns[column].map((card) => (
                <BoardCardLink key={card.vocab_id} card={card} column={column} />
              ))}
            </ul>
          </section>
        ))}
      </div>
    </>
  )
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

      {listView ? <WordList slice={slice} /> : <WordBoard slice={slice} />}
    </div>
  )
}
