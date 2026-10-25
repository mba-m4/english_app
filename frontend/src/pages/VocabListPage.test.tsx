import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getVocabOverview, listVocab } from '../api/vocab'
import { renderWithQuery } from '../test/render'
import { hungry, overview } from '../test/vocabFixtures'
import { VocabListPage } from './VocabListPage'

vi.mock('../api/vocab')

beforeEach(() => {
  vi.mocked(getVocabOverview).mockResolvedValue(overview)
  vi.mocked(listVocab).mockResolvedValue({ items: [hungry], total: 1, page: 1, page_size: 50 })
})

afterEach(() => {
  vi.resetAllMocks()
})

describe('VocabListPage', () => {
  it('lists the words of the chosen level with meaning and level', async () => {
    renderWithQuery(<VocabListPage />, { route: '/vocab?cefr=A1' })

    expect(await screen.findByRole('heading', { name: 'CEFR A1' })).toBeInTheDocument()
    expect(listVocab).toHaveBeenCalledWith(expect.objectContaining({ cefr: 'A1' }))
    const row = await screen.findByRole('link', { name: /hungry/ })
    expect(row).toHaveAttribute('href', '/vocab/5')
    expect(row).toHaveTextContent('おなかがすいた')
    expect(row).toHaveTextContent('A1')
    expect(screen.getByText('1件')).toBeInTheDocument()
  })

  it('titles a scene list with the tag name', async () => {
    renderWithQuery(<VocabListPage />, { route: '/vocab?tag_id=1' })

    expect(await screen.findByRole('heading', { name: '日常' })).toBeInTheDocument()
    expect(listVocab).toHaveBeenCalledWith(expect.objectContaining({ tagId: 1 }))
  })

  it.each([
    ['/vocab?kind=word', 'すべての単語', { kind: 'word' }],
    ['/vocab?kind=idiom', '熟語・句動詞', { kind: 'idiom' }],
    ['/vocab?cefr=none', 'レベル未判定', { cefr: 'none' }],
  ])('titles %s as %s', async (route, title, params) => {
    renderWithQuery(<VocabListPage />, { route })

    expect(await screen.findByRole('heading', { name: title })).toBeInTheDocument()
    expect(listVocab).toHaveBeenCalledWith(expect.objectContaining(params))
  })

  it('searches within the list', async () => {
    const user = userEvent.setup()
    renderWithQuery(<VocabListPage />, { route: '/vocab?kind=word' })

    await user.type(await screen.findByRole('searchbox', { name: '単語を検索' }), 'hun')

    expect(listVocab).toHaveBeenLastCalledWith(
      expect.objectContaining({ kind: 'word', query: 'hun' }),
    )
  })

  it('marks words without a meaning yet', async () => {
    vi.mocked(listVocab).mockResolvedValue({
      items: [{ ...hungry, meanings: [], cefr: null }],
      total: 1,
      page: 1,
      page_size: 50,
    })
    renderWithQuery(<VocabListPage />, { route: '/vocab?kind=word' })

    const row = await screen.findByRole('link', { name: /hungry/ })
    expect(row).toHaveTextContent('意味は未登録')
    expect(row).toHaveTextContent('未判定')
  })

  it('says so when the list is empty', async () => {
    vi.mocked(listVocab).mockResolvedValue({ items: [], total: 0, page: 1, page_size: 50 })
    renderWithQuery(<VocabListPage />, { route: '/vocab?cefr=C2' })

    expect(await screen.findByText('まだ単語がありません。')).toBeInTheDocument()
  })

  it('pages through long lists', async () => {
    vi.mocked(listVocab).mockResolvedValue({ items: [hungry], total: 120, page: 1, page_size: 50 })
    const user = userEvent.setup()
    renderWithQuery(<VocabListPage />, { route: '/vocab?kind=word' })

    await user.click(await screen.findByRole('button', { name: '次へ' }))

    expect(listVocab).toHaveBeenLastCalledWith(expect.objectContaining({ page: 2 }))
  })
})
