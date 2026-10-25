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
        <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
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

  const { accuracy, streak_days, reviews_today, mastered_ratio, weak_words } = stats.data
  const figures = [
    { label: '正答率', value: accuracy === null ? '—' : percent(accuracy) },
    { label: '今日の解答', value: `${reviews_today}問` },
    { label: '覚えた割合', value: percent(mastered_ratio) },
  ]

  return (
    <div className="space-y-6">
      {header}

      <p className="flex items-baseline gap-2">
        <span className="text-6xl leading-none font-bold text-accent tabular-nums">
          {streak_days}日
        </span>
        <span className="text-base font-bold">連続で学習中</span>
      </p>

      <dl className="grid grid-cols-3 border-y border-line">
        {figures.map((f) => (
          <div key={f.label} className="border-r border-line py-3 text-center last:border-r-0">
            <dt className="text-[11px] text-muted">{f.label}</dt>
            <dd className="text-xl font-bold tabular-nums">{f.value}</dd>
          </div>
        ))}
      </dl>

      <StudyCalendarSection />

      {weak_words.length > 0 && (
        <section className="space-y-2">
          <h3 className="text-sm font-medium text-ink-soft">よく間違える単語</h3>
          <ul aria-label="よく間違える単語">
            {weak_words.map((w) => (
              <li
                key={w.study_item_id}
                className="flex items-center gap-3 border-b border-line-soft py-3"
              >
                <Link
                  to={`/vocab/${w.vocab_id}`}
                  className="min-w-0 flex-1 break-words hover:text-accent hover:underline"
                >
                  <span className="font-serif">{w.headword}</span>
                  {w.meaning_ja && <span className="block text-sm text-muted">{w.meaning_ja}</span>}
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
