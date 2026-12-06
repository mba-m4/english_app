import { screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { listDiaries } from '../api/diary'
import { renderWithQuery } from '../test/render'
import { DiaryListPage } from './DiaryListPage'

vi.mock('../api/diary')

afterEach(() => {
  vi.resetAllMocks()
})

describe('DiaryListPage', () => {
  it('lists diaries newest first with their overall band', async () => {
    vi.mocked(listDiaries).mockResolvedValue([
      {
        id: 4,
        written_on: '2026-12-07',
        excerpt: 'Today I went to the park.',
        overall_band: 6.5,
        word_count: 5,
        correction_count: 3,
      },
      {
        id: 2,
        written_on: '2026-12-01',
        excerpt: 'I cooked curry.',
        overall_band: 5,
        word_count: 2,
        correction_count: 4,
      },
    ])
    renderWithQuery(<DiaryListPage />)

    const items = await screen.findAllByRole('listitem')
    expect(items[0]).toHaveTextContent('2026/12/7')
    expect(items[0]).toHaveTextContent('6.5')
    expect(items[0]).toHaveTextContent('Today I went to the park.')
    expect(items[0]).toHaveTextContent('直し3件')
    expect(within(items[0]).getByRole('link')).toHaveAttribute('href', '/diary/4')
    expect(items[1]).toHaveTextContent('5.0')
  })

  it('explains how to write one when there is none', async () => {
    vi.mocked(listDiaries).mockResolvedValue([])
    renderWithQuery(<DiaryListPage />)

    expect(await screen.findByText(/Claude Desktop/)).toBeInTheDocument()
  })
})
