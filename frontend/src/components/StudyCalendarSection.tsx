import { useQuery } from '@tanstack/react-query'
import { getStudyCalendar } from '../api/study'

/** "2026-10-08" → "10/8" */
function monthDay(isoDate: string): string {
  const [, month, day] = isoDate.split('-').map(Number)
  return `${month}/${day}`
}

function heatClass(reviews: number): string {
  if (reviews === 0) return 'bg-stone-100'
  if (reviews < 5) return 'bg-emerald-200'
  if (reviews < 10) return 'bg-emerald-400'
  return 'bg-emerald-600'
}

export function StudyCalendarSection() {
  const calendar = useQuery({ queryKey: ['study-calendar'], queryFn: getStudyCalendar })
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
      <section className="space-y-2">
        <h3 className="text-sm font-medium text-stone-700">学習カレンダー</h3>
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
        <p className="text-xs text-stone-500">
          直近12週で{total}問・{activeDays}日
        </p>
      </section>

      <section className="space-y-2">
        <h3 className="text-sm font-medium text-stone-700">復習予定（2週間）</h3>
        <ul aria-label="復習予定" className="space-y-1">
          {forecast.map((day, i) => (
            <li key={day.date} className="flex items-center gap-2 text-sm tabular-nums">
              <span className="w-12 shrink-0 text-stone-600">
                {i === 0 ? '今日' : monthDay(day.date)}
              </span>
              <span className="h-2 flex-1 overflow-hidden rounded-full bg-stone-100">
                <span
                  className="block h-full rounded-full bg-emerald-500"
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
