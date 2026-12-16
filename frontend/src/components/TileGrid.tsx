import type { ReactNode } from 'react'
import { Link } from 'react-router'
import type { RecallCounts } from '../types/study'
import { ProgressRing } from './ProgressRing'

export interface Tile {
  to: string
  title: string
  /** Small line under the title, e.g. a count. */
  detail?: ReactNode
  /** Large mark at the top left, e.g. a level. */
  mark?: ReactNode
  /** Learning states of the section, drawn as a ring at the top right. */
  progress?: RecallCounts
  accent?: boolean
}

/** Book-shelf style grid: each tile opens one slice of the word book. */
export function TileGrid({ tiles }: { tiles: Tile[] }) {
  return (
    <ul className="grid grid-cols-2 gap-3">
      {tiles.map((tile) => (
        <li key={tile.to}>
          <Link
            to={tile.to}
            className={`flex min-h-28 flex-col justify-between rounded-2xl border p-4 transition-colors ${
              tile.accent
                ? 'border-accent bg-accent text-white hover:bg-accent-strong'
                : 'border-line bg-white hover:border-accent'
            }`}
          >
            {(tile.mark || tile.progress) && (
              <span className="flex items-start justify-between gap-2">
                <span className="font-serif text-3xl leading-none font-bold">{tile.mark}</span>
                {tile.progress && <ProgressRing counts={tile.progress} />}
              </span>
            )}
            <span className="block">
              <span className="block text-[15px] font-bold">{tile.title}</span>
              {tile.detail !== undefined && (
                <span
                  className={`block text-xs tabular-nums ${tile.accent ? 'text-white/85' : 'text-muted'}`}
                >
                  {tile.detail}
                  {/* The exact count, since one word is a sliver of a big ring. */}
                  {tile.progress && tile.progress.remembered > 0 && (
                    <span>・覚えた {tile.progress.remembered}</span>
                  )}
                </span>
              )}
            </span>
          </Link>
        </li>
      ))}
    </ul>
  )
}

export function PageHeader({
  title,
  back,
}: {
  title: string
  /** `onClick` replaces following the link, e.g. to go back in history instead. */
  back?: { to: string; label: string; onClick?: () => void }
}) {
  return (
    <header className="space-y-1">
      {back && (
        <Link
          to={back.to}
          onClick={
            back.onClick &&
            ((e) => {
              e.preventDefault()
              back.onClick?.()
            })
          }
          className="text-sm text-accent hover:underline"
        >
          ← {back.label}
        </Link>
      )}
      <h2 className="text-[26px] font-bold tracking-wide">{title}</h2>
    </header>
  )
}

export function ErrorAlert({ error }: { error: unknown }) {
  return (
    <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
      {error instanceof Error ? error.message : '不明なエラーが発生しました'}
    </p>
  )
}
