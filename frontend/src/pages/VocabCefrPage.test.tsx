import { screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getStudyProgress } from '../api/study'
import { getVocabOverview } from '../api/vocab'
import { renderWithQuery } from '../test/render'
import { overview, progress } from '../test/vocabFixtures'
import { VocabCefrPage } from './VocabCefrPage'

vi.mock('../api/vocab')
vi.mock('../api/study')

beforeEach(() => {
  vi.mocked(getStudyProgress).mockResolvedValue(progress)
})

afterEach(() => {
  vi.resetAllMocks()
})

describe('VocabCefrPage', () => {
  it('shows a tile for each level from A1 to C2 and the undetermined ones', async () => {
    vi.mocked(getVocabOverview).mockResolvedValue(overview)
    renderWithQuery(<VocabCefrPage />)

    const a1 = await screen.findByRole('link', { name: /A1/ })
    expect(a1).toHaveAttribute('href', '/vocab?cefr=A1')
    expect(await within(a1).findByText('4件')).toBeInTheDocument()
    expect(within(a1).getByText('入門')).toBeInTheDocument()
    for (const level of ['A2', 'B1', 'B2', 'C1', 'C2']) {
      expect(screen.getByRole('link', { name: new RegExp(level) })).toHaveAttribute(
        'href',
        `/vocab?cefr=${level}`,
      )
    }
    const none = screen.getByRole('link', { name: /未判定/ })
    expect(none).toHaveAttribute('href', '/vocab?cefr=none')
    expect(within(none).getByText('3件')).toBeInTheDocument()
  })

  it('shows how far each level is learned', async () => {
    vi.mocked(getVocabOverview).mockResolvedValue(overview)
    renderWithQuery(<VocabCefrPage />)

    const a1 = await screen.findByRole('link', { name: /A1/ })
    expect(await within(a1).findByRole('img', { name: /^覚えた 50%/ })).toBeInTheDocument()
    expect(within(screen.getByRole('link', { name: /A2/ })).getByRole('img')).toHaveAccessibleName(
      /^覚えた 0%（未学習 3/,
    )
    expect(within(screen.getByRole('link', { name: /C1/ })).getByRole('img')).toHaveAccessibleName(
      /^未登録/,
    )
  })
})
