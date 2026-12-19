import { screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getSyllabus } from '../api/curriculum'
import { getTodayMenu } from '../api/today'
import { listDiaries } from '../api/diary'
import { getStudyProgress } from '../api/study'
import { getVocabOverview } from '../api/vocab'
import { renderWithQuery } from '../test/render'
import { grammar } from '../test/curriculumFixtures'
import { overview, progress } from '../test/vocabFixtures'
import { HomePage } from './HomePage'

vi.mock('../api/vocab')
vi.mock('../api/study')
vi.mock('../api/diary')
vi.mock('../api/curriculum')
vi.mock('../api/today')

beforeEach(() => {
  vi.mocked(getVocabOverview).mockResolvedValue(overview)
  vi.mocked(getStudyProgress).mockResolvedValue(progress)
  vi.mocked(getSyllabus).mockResolvedValue(grammar)
  vi.mocked(getTodayMenu).mockResolvedValue({ minutes: 30, total_minutes: 0, items: [] })
  vi.mocked(listDiaries).mockResolvedValue([
    {
      id: 2,
      written_on: '2026-12-18',
      excerpt: 'I have decided…',
      overall_band: 4.5,
      word_count: 3,
      correction_count: 2,
    },
  ])
})

afterEach(() => {
  vi.resetAllMocks()
})

function course(name: string) {
  return screen.getByRole('link', { name: new RegExp(`^${name}`) })
}

describe('HomePage', () => {
  it('opens each course from its card', async () => {
    renderWithQuery(<HomePage />)

    expect(await screen.findByRole('heading', { name: '英語アプリ' })).toBeInTheDocument()
    expect(await screen.findByRole('region', { name: '今日のメニュー' })).toBeInTheDocument()
    expect(course('単語')).toHaveAttribute('href', '/words')
    expect(course('英文法')).toHaveAttribute('href', '/grammar')
    expect(course('IELTS')).toHaveAttribute('href', '/ielts')
    expect(course('英語日記')).toHaveAttribute('href', '/diary')
  })

  it('shows how each course is going', async () => {
    renderWithQuery(<HomePage />)

    expect(await within(course('単語')).findByText('12語・熟語')).toBeInTheDocument()
    expect(within(course('単語')).getByRole('img', { name: /覚えた/ })).toBeInTheDocument()
    expect(await within(course('英文法')).findByText('1 / 3 講義を読んだ')).toBeInTheDocument()
    expect(within(course('IELTS')).getByText(/General Training/)).toBeInTheDocument()
    expect(
      await within(course('英語日記')).findByText('最新 12/18・Overall 4.5'),
    ).toBeInTheDocument()
  })

  it('invites the first diary', async () => {
    vi.mocked(listDiaries).mockResolvedValue([])
    renderWithQuery(<HomePage />)

    expect(await within(course('英語日記')).findByText('まだ日記がありません')).toBeInTheDocument()
  })
})
