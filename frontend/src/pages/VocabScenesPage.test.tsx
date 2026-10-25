import { screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { getVocabOverview } from '../api/vocab'
import { renderWithQuery } from '../test/render'
import { overview } from '../test/vocabFixtures'
import { VocabScenesPage } from './VocabScenesPage'

vi.mock('../api/vocab')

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

  it('points to tag management when there are no scenes yet', async () => {
    vi.mocked(getVocabOverview).mockResolvedValue({ ...overview, tags: [] })
    renderWithQuery(<VocabScenesPage />)

    expect(await screen.findByText(/シーンがまだありません/)).toBeInTheDocument()
  })
})
