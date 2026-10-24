import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { GearIcon } from '../components/icons'
import { getStudyStats } from '../api/study'
import { StudyCalendarSection } from '../components/StudyCalendarSection'

const percent = (ratio: number) => `${Math.round(ratio * 100)}%`

export function StatsPage() {
  const stats = useQuery({ queryKey: ['study-stats'], queryFn: getStudyStats })

  const header = (
    <header className="flex items-center justify-between">
      <h2 className="text-[26px] font-bold tracking-wide">統計</h2>
      <Link
        to="/settings"
        aria-label="設定"
        className="flex size-11 items-center justify-center rounded-full border border-line text-ink hover:bg-line-soft"
      >
        <GearIcon width={20} height={20} />
      </Link>
    </header>
  )

  if (stats.isError) {
    return (
      <div className="space-y-6">
        {header}
        <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
          {stats.error.message}
        </p>
      </div>
    )
  }
  if (!stats.data) {
    return (
      <div className="space-y-6">
        {header}
        <p className="text-muted">読み込み中…</p>
      </div>
    )
  }

  const { accuracy, streak_days, reviews_today, mastered_ratio, weak_expressions } = stats.data
  const tiles = [
    { label: '正答率', value: accuracy === null ? '—' : percent(accuracy) },
    { label: '連続学習', value: `${streak_days}日` },
    { label: '今日の解答', value: `${reviews_today}問` },
    { label: '覚えた割合', value: percent(mastered_ratio) },
  ]

  return (
    <div className="space-y-6">
      {header}

      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {tiles.map((t) => (
          <div key={t.label} className="rounded-lg border border-stone-200 bg-white px-4 py-3">
            <dt className="text-xs text-stone-500">{t.label}</dt>
            <dd className="text-2xl font-semibold tabular-nums">{t.value}</dd>
          </div>
        ))}
      </dl>

      <StudyCalendarSection />

      {weak_expressions.length > 0 && (
        <section className="space-y-2">
          <h3 className="text-sm font-medium text-stone-700">よく間違える表現</h3>
          <ul aria-label="よく間違える表現" className="space-y-2">
            {weak_expressions.map((w) => (
              <li
                key={w.study_item_id}
                className="flex items-center gap-3 rounded-lg border border-stone-200 bg-white px-4 py-3"
              >
                <Link
                  to={`/entries/${w.entry_id}`}
                  className="min-w-0 flex-1 break-words hover:text-emerald-800 hover:underline"
                >
                  {w.japanese_text}
                  <span className="block text-sm text-stone-600">{w.english_text}</span>
                </Link>
                <span className="shrink-0 text-sm text-red-700 tabular-nums">{w.miss_count}回</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}
