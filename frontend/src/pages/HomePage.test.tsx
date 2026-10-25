import { screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { getVocabOverview } from '../api/vocab'
import { renderWithQuery } from '../test/render'
import { overview } from '../test/vocabFixtures'
import { HomePage } from './HomePage'

vi.mock('../api/vocab')

afterEach(() => {
  vi.resetAllMocks()
})

function tile(name: string) {
  return screen.getByRole('link', { name: new RegExp(name) })
}

describe('HomePage', () => {
  it('shows the word book as tiles instead of every word', async () => {
    vi.mocked(getVocabOverview).mockResolvedValue(overview)
    renderWithQuery(<HomePage />)

    expect(await screen.findByRole('link', { name: /すべての単語/ })).toHaveAttribute(
      'href',
      '/vocab?kind=word',
    )
    expect(await within(tile('すべての単語')).findByText('10語')).toBeInTheDocument()
    expect(tile('CEFR別')).toHaveAttribute('href', '/vocab/cefr')
    expect(tile('シーン別')).toHaveAttribute('href', '/vocab/scenes')
    expect(within(tile('シーン別')).getByText('2シーン')).toBeInTheDocument()
    expect(tile('熟語・句動詞')).toHaveAttribute('href', '/vocab?kind=idiom')
    expect(within(tile('熟語・句動詞')).getByText('2件')).toBeInTheDocument()
    expect(tile('翻訳する')).toHaveAttribute('href', '/new')
    expect(tile('その他')).toHaveAttribute('href', '/more')
    expect(screen.queryByText('hungry')).not.toBeInTheDocument()
  })

  it('still offers translating while the counts load or fail', async () => {
    vi.mocked(getVocabOverview).mockRejectedValue(new Error('サーバーに接続できません'))
    renderWithQuery(<HomePage />)

    expect(await screen.findByRole('alert')).toHaveTextContent('サーバーに接続できません')
    expect(tile('翻訳する')).toHaveAttribute('href', '/new')
  })
})
