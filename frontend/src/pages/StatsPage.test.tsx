import { screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { getStudyStats } from '../api/study'
import { renderWithQuery } from '../test/render'
import { StatsPage } from './StatsPage'

vi.mock('../api/study')

afterEach(() => {
  vi.resetAllMocks()
})

describe('StatsPage', () => {
  it('shows the headline numbers and the most-missed expressions', async () => {
    vi.mocked(getStudyStats).mockResolvedValue({
      total_reviews: 40,
      reviews_today: 6,
      accuracy: 0.725,
      streak_days: 3,
      mastered_ratio: 0.25,
      weak_expressions: [
        {
          study_item_id: 1,
          entry_id: 102,
          english_text: "He's so annoying.",
          japanese_text: 'むかつく',
          miss_count: 4,
        },
      ],
    })

    renderWithQuery(<StatsPage />)

    expect(await screen.findByText('73%')).toBeInTheDocument()
    expect(screen.getByText('3日')).toBeInTheDocument()
    expect(screen.getByText('6問')).toBeInTheDocument()
    expect(screen.getByText('25%')).toBeInTheDocument()
    const weak = screen.getByRole('list', { name: 'よく間違える表現' })
    expect(within(weak).getByRole('link', { name: /むかつく/ })).toHaveAttribute(
      'href',
      '/entries/102',
    )
    expect(within(weak).getByText('4回')).toBeInTheDocument()
  })

  it('shows a dash for accuracy before any review', async () => {
    vi.mocked(getStudyStats).mockResolvedValue({
      total_reviews: 0,
      reviews_today: 0,
      accuracy: null,
      streak_days: 0,
      mastered_ratio: 0,
      weak_expressions: [],
    })

    renderWithQuery(<StatsPage />)

    expect(await screen.findByText('—')).toBeInTheDocument()
    expect(screen.queryByRole('list', { name: 'よく間違える表現' })).not.toBeInTheDocument()
  })
})
