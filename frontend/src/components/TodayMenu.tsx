import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { getTodayMenu } from '../api/today'
import type { TodayItem } from '../types/today'
import { ErrorAlert } from './TileGrid'

function Check({ done }: { done: boolean }) {
  return (
    <span
      aria-hidden="true"
      className={`flex size-6 shrink-0 items-center justify-center rounded-full border-2 text-xs font-bold ${
        done ? 'border-accent bg-accent text-white' : 'border-line text-transparent'
      }`}
    >
      ✓
    </span>
  )
}

function Row({ item, step }: { item: TodayItem; step: number }) {
  const body = (
    <>
      <Check done={item.done} />
      <span className="min-w-0 flex-1 space-y-0.5">
        <span className="flex items-baseline gap-2">
          <span className="text-xs text-muted tabular-nums">{step}.</span>
          <span className={`font-bold ${item.done ? 'text-muted line-through' : ''}`}>
            {item.title}
          </span>
          {item.done && <span className="text-[11px] font-bold text-accent-strong">完了</span>}
        </span>
        <span className="block text-sm text-ink-soft">{item.detail}</span>
        {item.hint && !item.done && <span className="block text-xs text-muted">{item.hint}</span>}
      </span>
      <span className="shrink-0 text-xs text-muted tabular-nums">{item.minutes}分</span>
    </>
  )
  const layout = 'flex items-start gap-3 px-4 py-3'
  return item.to ? (
    <Link to={item.to} className={`${layout} hover:bg-line-soft`}>
      {body}
    </Link>
  ) : (
    <div className={layout}>{body}</div>
  )
}

/** What to do today, top to bottom (built by the app from the records, no AI). */
export function TodayMenu() {
  const menu = useQuery({ queryKey: ['today'], queryFn: getTodayMenu })

  if (menu.isError) return <ErrorAlert error={menu.error} />
  const data = menu.data
  const done = data?.items.filter((i) => i.done).length ?? 0
  const all = data !== undefined && data.items.length > 0 && done === data.items.length

  return (
    <section
      aria-label="今日のメニュー"
      className="overflow-hidden rounded-2xl border border-accent/40"
    >
      <header className="flex items-baseline justify-between gap-2 bg-accent-soft/60 px-4 py-3">
        <h3 className="text-lg font-bold">今日のメニュー</h3>
        {data && (
          <span className="text-xs text-muted">
            {done} / {data.items.length} 完了・目安 {data.total_minutes}分
          </span>
        )}
      </header>
      {all && (
        <p className="bg-accent px-4 py-2 text-center text-sm font-bold text-white">
          今日のメニューはすべて完了
        </p>
      )}
      {!data ? (
        <p className="px-4 py-3 text-sm text-muted">読み込み中…</p>
      ) : data.items.length === 0 ? (
        <p className="px-4 py-3 text-sm text-muted">今日やることはありません。</p>
      ) : (
        <ul className="divide-y divide-line-soft">
          {data.items.map((item, i) => (
            <li key={`${item.key}-${i}`}>
              <Row item={item} step={i + 1} />
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
