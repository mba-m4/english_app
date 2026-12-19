import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getStudyProgress } from '../api/study'
import { getVocabOverview, listVocab } from '../api/vocab'
import { renderWithQuery } from '../test/render'
import { overview, progress } from '../test/vocabFixtures'
import { WordsHomePage } from './WordsHomePage'

vi.mock('../api/vocab')
vi.mock('../api/study')

beforeEach(() => {
  vi.mocked(getStudyProgress).mockResolvedValue(progress)
})

afterEach(() => {
  vi.resetAllMocks()
})

function tile(name: string) {
  return screen.getByRole('link', { name: new RegExp(name) })
}

describe('WordsHomePage', () => {
  it('shows the word book as tiles instead of every word', async () => {
    vi.mocked(getVocabOverview).mockResolvedValue(overview)
    renderWithQuery(<WordsHomePage />)

    // Really everything: words and idioms (it used to open words only and left idioms out).
    expect(await screen.findByRole('link', { name: /すべての単語・熟語/ })).toHaveAttribute(
      'href',
      '/vocab',
    )
    expect(
      await within(tile('すべての単語・熟語')).findByText(`${overview.total}件`),
    ).toBeInTheDocument()
    expect(tile('CEFR別')).toHaveAttribute('href', '/vocab/cefr')
    expect(tile('シーン別')).toHaveAttribute('href', '/vocab/scenes')
    expect(within(tile('シーン別')).getByText('2シーン')).toBeInTheDocument()
    expect(tile('熟語・句動詞')).toHaveAttribute('href', '/vocab?kind=idiom')
    expect(within(tile('熟語・句動詞')).getByText('2件')).toBeInTheDocument()
    expect(tile('翻訳する')).toHaveAttribute('href', '/new')
    // Its contents moved to the 設定 tab.
    expect(screen.queryByRole('link', { name: /その他/ })).not.toBeInTheDocument()
    expect(screen.queryByText('hungry')).not.toBeInTheDocument()
  })

  it('opens the IELTS topics', async () => {
    vi.mocked(getVocabOverview).mockResolvedValue(overview)
    renderWithQuery(<WordsHomePage />)

    expect(await screen.findByRole('link', { name: /IELTS 話題別/ })).toHaveAttribute(
      'href',
      '/vocab/ielts',
    )
  })

  it('links to the words registered today with their count', async () => {
    vi.mocked(getVocabOverview).mockResolvedValue(overview)
    vi.mocked(listVocab).mockResolvedValue({ items: [], total: 4, page: 1, page_size: 1 })
    renderWithQuery(<WordsHomePage />)

    const today = await screen.findByRole('link', { name: /今日登録した単語/ })
    expect(today).toHaveAttribute('href', '/vocab?added=today')
    expect(await within(today).findByText('4語')).toBeInTheDocument()
    expect(listVocab).toHaveBeenCalledWith(expect.objectContaining({ added: 'today' }))
  })

  it("shows how far the whole book, idioms and today's words are learned", async () => {
    vi.mocked(getVocabOverview).mockResolvedValue(overview)
    vi.mocked(listVocab).mockResolvedValue({ items: [], total: 4, page: 1, page_size: 1 })
    renderWithQuery(<WordsHomePage />)

    const all = await screen.findByRole('link', { name: /すべての単語・熟語/ })
    expect(await within(all).findByRole('img', { name: /^覚えた 33%/ })).toBeInTheDocument()
    expect(within(tile('熟語・句動詞')).getByRole('img')).toHaveAccessibleName(/^覚えた 0%/)
    expect(within(tile('今日登録した単語')).getByRole('img')).toHaveAccessibleName(/未学習 4/)
    // The shelves of levels and scenes show the whole of what they hold.
    expect(within(tile('CEFR別')).getByRole('img')).toHaveAccessibleName(/^覚えた 33%/)
    expect(within(tile('シーン別')).getByRole('img')).toHaveAccessibleName(/^覚えた 57%/)
  })

  it('still offers translating while the counts load or fail', async () => {
    vi.mocked(getVocabOverview).mockRejectedValue(new Error('サーバーに接続できません'))
    renderWithQuery(<WordsHomePage />)

    expect(await screen.findByRole('alert')).toHaveTextContent('サーバーに接続できません')
    expect(tile('翻訳する')).toHaveAttribute('href', '/new')
  })

  it('searches words from the box at the top', async () => {
    vi.mocked(getVocabOverview).mockResolvedValue(overview)
    const user = userEvent.setup()
    renderWithQuery(
      <Routes>
        <Route path="/" element={<WordsHomePage />} />
        <Route path="/search" element={<p>search page</p>} />
      </Routes>,
    )

    await user.type(screen.getByRole('searchbox', { name: '単語を検索' }), 'airport{Enter}')

    expect(await screen.findByText('search page')).toBeInTheDocument()
  })
})
