import { useQuery } from '@tanstack/react-query'
import { getStudyCalendar, getStudyOverview } from '../api/study'
import { CheckIcon } from './icons'

/** "2026-10-08" → "10/8" */
function monthDay(isoDate: string): string {
  const [, month, day] = isoDate.split('-').map(Number)
  return `${month}/${day}`
}

const WEEKDAYS = ['日', '月', '火', '水', '木', '金', '土']

/** "2026-10-08" → "10/8（木）" */
function dayLabel(isoDate: string): string {
  const weekday = WEEKDAYS[new Date(`${isoDate}T00:00:00Z`).getUTCDay()]
  return `${monthDay(isoDate)}（${weekday}）`
}

function WeekSection({ days, goal }: { days: { date: string; reviews: number }[]; goal?: number }) {
  const scale = Math.max(goal ?? 0, ...days.map((d) => d.reviews), 1)
  return (
    <section className="space-y-3">
      <ol aria-label="直近7日" className="grid grid-cols-7 gap-1.5">
        {days.map((day, i) => {
          const isToday = i === days.length - 1
          const label = isToday ? '今日' : WEEKDAYS[new Date(`${day.date}T00:00:00Z`).getUTCDay()]
          const done = day.reviews > 0
          return (
            <li
              key={day.date}
              aria-label={`${isToday ? '今日' : dayLabel(day.date)} ${day.reviews}問`}
              className="flex flex-col items-center gap-1"
            >
              <span aria-hidden="true" className="text-[11px] text-muted">
                {label}
              </span>
              <span
                aria-hidden="true"
                className={`flex size-8 items-center justify-center rounded-full border-2 text-white ${
                  done ? 'border-accent bg-accent' : 'border-dashed border-line'
                }`}
              >
                {done && <CheckIcon width={16} height={16} strokeWidth={3} />}
              </span>
            </li>
          )
        })}
      </ol>

      <div
        aria-hidden="true"
        className="relative grid h-28 grid-cols-7 items-end gap-2.5 border-b border-line"
      >
        {goal !== undefined && (
          <span
            className="absolute inset-x-0 border-t-2 border-dashed border-learning"
            style={{ bottom: `${(goal / scale) * 100}%` }}
          />
        )}
        {days.map((day) => (
          <span key={day.date} className="flex h-full flex-col items-center justify-end gap-1">
            <span className="text-[11px] text-ink-soft tabular-nums">{day.reviews}</span>
            <span
              className="block w-full max-w-7 rounded-t-md bg-accent"
              style={{ height: `${(day.reviews / scale) * 80}%` }}
            />
          </span>
        ))}
      </div>
      {goal !== undefined && <p className="text-xs text-muted">点線は目標 {goal}問</p>}
    </section>
  )
}

function heatClass(reviews: number): string {
  if (reviews === 0) return 'bg-line-soft'
  if (reviews < 5) return 'bg-accent-soft'
  if (reviews < 10) return 'bg-accent/60'
  return 'bg-accent'
}

export function StudyCalendarSection() {
  const calendar = useQuery({ queryKey: ['study-calendar'], queryFn: getStudyCalendar })
  const overview = useQuery({
    queryKey: ['study-overview', undefined],
    queryFn: () => getStudyOverview(),
  })
  if (!calendar.data) return null

  const { days, forecast } = calendar.data
  const weeks = Array.from({ length: Math.ceil(days.length / 7) }, (_, w) =>
    days.slice(w * 7, w * 7 + 7),
  )
  const total = days.reduce((sum, d) => sum + d.reviews, 0)
  const activeDays = days.filter((d) => d.reviews > 0).length
  const maxDue = Math.max(1, ...forecast.map((d) => d.due))

  return (
    <>
      <WeekSection days={days.slice(-7)} goal={overview.data?.daily_goal} />

      <section className="space-y-2">
        <h3 className="text-sm font-medium text-ink-soft">学習カレンダー</h3>
        {/* Each week is a column of seven days, oldest week on the left. */}
        <div role="grid" aria-label="学習カレンダー" className="flex gap-1">
          {weeks.map((week) => (
            <div role="row" key={week[0].date} className="flex flex-col gap-1">
              {week.map((day) => (
                <div
                  role="gridcell"
                  key={day.date}
                  aria-label={`${monthDay(day.date)} ${day.reviews}問`}
                  title={`${monthDay(day.date)} ${day.reviews}問`}
                  className={`size-3.5 rounded-sm ${heatClass(day.reviews)}`}
                />
              ))}
            </div>
          ))}
        </div>
        <p className="text-xs text-muted">
          直近12週で{total}問・{activeDays}日
        </p>
      </section>

      <section className="space-y-2">
        <h3 className="text-sm font-medium text-ink-soft">復習予定（2週間）</h3>
        <ul aria-label="復習予定" className="space-y-1">
          {forecast.map((day, i) => (
            <li key={day.date} className="flex items-center gap-2 text-sm tabular-nums">
              <span className="w-12 shrink-0 text-muted">
                {i === 0 ? '今日' : monthDay(day.date)}
              </span>
              <span className="h-2 flex-1 overflow-hidden rounded-full bg-line-soft">
                <span
                  className="block h-full rounded-full bg-accent"
                  style={{ width: `${(day.due / maxDue) * 100}%` }}
                />
              </span>
              <span className="w-10 shrink-0 text-right">{day.due}件</span>
            </li>
          ))}
        </ul>
      </section>
    </>
  )
}
