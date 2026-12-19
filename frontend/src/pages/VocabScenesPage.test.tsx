import { screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getStudyProgress } from '../api/study'
import { getVocabOverview } from '../api/vocab'
import { renderWithQuery } from '../test/render'
import { overview, progress } from '../test/vocabFixtures'
import { VocabScenesPage } from './VocabScenesPage'

vi.mock('../api/vocab')
vi.mock('../api/study')

beforeEach(() => {
  vi.mocked(getStudyProgress).mockResolvedValue(progress)
})

afterEach(() => {
  vi.resetAllMocks()
})

describe('VocabScenesPage', () => {
  it('shows a tile for each scene tag with its word count', async () => {
    vi.mocked(getVocabOverview).mockResolvedValue(overview)
    renderWithQuery(<VocabScenesPage />)

    const daily = await screen.findByRole('link', { name: /日常/ })
    expect(daily).toHaveAttribute('href', '/vocab?tag_id=1')
    expect(within(daily).getByText('7件')).toBeInTheDocument()
    expect(within(screen.getByRole('link', { name: /旅行/ })).getByText('0件')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'シーンを管理' })).toHaveAttribute('href', '/tags')
  })

  it('leaves the IELTS topics to their own page', async () => {
    vi.mocked(getVocabOverview).mockResolvedValue({
      ...overview,
      tags: [...overview.tags, { id: 9, name: '教育', color: '#2F6E58', kind: 'ielts', count: 3 }],
    })
    renderWithQuery(<VocabScenesPage />)

    await screen.findByRole('link', { name: /日常/ })
    expect(screen.queryByRole('link', { name: /教育/ })).toBeNull()
  })

  it('shows how far each scene is learned', async () => {
    vi.mocked(getVocabOverview).mockResolvedValue(overview)
    renderWithQuery(<VocabScenesPage />)

    const daily = await screen.findByRole('link', { name: /日常/ })
    expect(await within(daily).findByRole('img', { name: /^覚えた 57%/ })).toBeInTheDocument()
    // No words with this scene yet: missing from the progress, shown as 未登録.
    expect(
      within(screen.getByRole('link', { name: /旅行/ })).getByRole('img'),
    ).toHaveAccessibleName(/^未登録/)
  })

  it('points to tag management when there are no scenes yet', async () => {
    vi.mocked(getVocabOverview).mockResolvedValue({ ...overview, tags: [] })
    renderWithQuery(<VocabScenesPage />)

    expect(await screen.findByText(/シーンがまだありません/)).toBeInTheDocument()
  })
})
