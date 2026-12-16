import { screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { getStudyCalendar, getStudyOverview } from '../api/study'
import { renderWithQuery } from '../test/render'
import type { StudyCalendar } from '../types/study'
import { StudyCalendarSection } from './StudyCalendarSection'

vi.mock('../api/study')

function isoDays(start: string, count: number): string[] {
  const first = new Date(`${start}T00:00:00Z`)
  return Array.from({ length: count }, (_, n) =>
    new Date(first.getTime() + n * 86_400_000).toISOString().slice(0, 10),
  )
}

const calendar: StudyCalendar = {
  days: isoDays('2026-07-19', 84).map((date) => ({
    date,
    reviews: date === '2026-10-08' ? 1 : date === '2026-10-10' ? 12 : 0,
  })),
  forecast: isoDays('2026-10-10', 14).map((date) => ({
    date,
    due: date === '2026-10-10' ? 1 : date === '2026-10-13' ? 3 : 0,
  })),
}

afterEach(() => {
  vi.resetAllMocks()
})

describe('StudyCalendarSection', () => {
  it('draws twelve weeks of reviews as a heatmap with a total', async () => {
    vi.mocked(getStudyCalendar).mockResolvedValue(calendar)
    renderWithQuery(<StudyCalendarSection />)

    const heatmap = await screen.findByRole('grid', { name: '学習カレンダー' })
    expect(within(heatmap).getAllByRole('gridcell')).toHaveLength(84)
    expect(within(heatmap).getByRole('gridcell', { name: '10/8 1問' })).toBeInTheDocument()
    expect(within(heatmap).getByRole('gridcell', { name: '10/10 12問' })).toBeInTheDocument()
    expect(screen.getByText('直近12週で13問・2日')).toBeInTheDocument()
  })

  it('lists the coming reviews, today first', async () => {
    vi.mocked(getStudyCalendar).mockResolvedValue(calendar)
    renderWithQuery(<StudyCalendarSection />)

    const forecast = await screen.findByRole('list', { name: '復習予定' })
    const rows = within(forecast).getAllByRole('listitem')
    expect(rows).toHaveLength(14)
    expect(rows[0]).toHaveTextContent('今日1件')
    expect(rows[3]).toHaveTextContent('10/133件')
  })

  it('shows the last seven days with today last and a goal line', async () => {
    vi.mocked(getStudyCalendar).mockResolvedValue(calendar)
    vi.mocked(getStudyOverview).mockResolvedValue({
      total: 51,
      due_count: 0,
      status_counts: { new: 51, forgotten: 0, learning: 0, remembered: 0 },
      reviews_today: 12,
      daily_goal: 20,
      time_limit_seconds: null,
      session_size: 20,
      auto_explanation: 'missed',
    })
    renderWithQuery(<StudyCalendarSection />)

    const week = await screen.findByRole('list', { name: '直近7日' })
    const days = within(week).getAllByRole('listitem')
    expect(days).toHaveLength(7)
    expect(days[6]).toHaveAccessibleName('今日 12問')
    expect(days[4]).toHaveAccessibleName('10/8（木） 1問')
    expect(days[5]).toHaveAccessibleName('10/9（金） 0問')
    expect(await screen.findByText('点線は目標 20問')).toBeInTheDocument()
  })
})
