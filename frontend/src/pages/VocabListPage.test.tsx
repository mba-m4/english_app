import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getStudyBoard } from '../api/study'
import { getVocabOverview, listVocab } from '../api/vocab'
import { renderWithQuery } from '../test/render'
import { hungry, overview } from '../test/vocabFixtures'
import { VocabListPage } from './VocabListPage'

vi.mock('../api/vocab')
vi.mock('../api/study')

beforeEach(() => {
  vi.mocked(getVocabOverview).mockResolvedValue(overview)
  vi.mocked(listVocab).mockResolvedValue({ items: [hungry], total: 1, page: 1, page_size: 50 })
  vi.mocked(getStudyBoard).mockResolvedValue({
    columns: {
      forgotten: [],
      new: [
        {
          vocab_id: 5,
          kind: 'word',
          headword: 'hungry',
          cefr: 'A1',
          meanings: ['おなかがすいた'],
          retention: null,
          due_date: null,
        },
      ],
      learning: [
        {
          vocab_id: 6,
          kind: 'word',
          headword: 'sleepy',
          cefr: 'A2',
          meanings: ['眠い'],
          retention: 0.8,
          due_date: '2026-10-28',
        },
      ],
      remembered: [],
    },
  })
})

afterEach(() => {
  vi.resetAllMocks()
})

describe('VocabListPage board', () => {
  it('shows the words as a board by how well they are remembered', async () => {
    renderWithQuery(<VocabListPage />, { route: '/vocab?cefr=A1&tag_id=1' })

    expect(await screen.findByRole('heading', { name: '日常' })).toBeInTheDocument()
    expect(getStudyBoard).toHaveBeenCalledWith({ kind: undefined, cefr: 'A1', tagId: 1 })
    const unstudied = await screen.findByRole('region', { name: '未学習' })
    const card = within(unstudied).getByRole('link', { name: /hungry/ })
    expect(screen.getByRole('region', { name: '覚えていない' })).toHaveTextContent('0件')
    expect(card).toHaveAttribute('href', '/vocab/5')
    expect(card).toHaveTextContent('おなかがすいた')
    const learning = screen.getByRole('region', { name: '覚えかけ' })
    expect(within(learning).getByRole('meter', { name: '記憶 80%' })).toBeInTheDocument()
    expect(screen.getByRole('region', { name: '覚えた' })).toHaveTextContent('0件')
    expect(listVocab).not.toHaveBeenCalled()
  })

  it('shows the words registered today or in the last 7 days, and the phrases they came from', async () => {
    const user = userEvent.setup()
    renderWithQuery(<VocabListPage />, { route: '/vocab?added=today&view=list' })

    expect(screen.getByRole('heading', { name: '今日登録した単語' })).toBeInTheDocument()
    expect(await screen.findByText('hungry')).toBeInTheDocument()
    expect(listVocab).toHaveBeenLastCalledWith(expect.objectContaining({ added: 'today' }))
    expect(screen.getByRole('link', { name: 'この単語を学習する' })).toHaveAttribute(
      'href',
      '/study?added=today',
    )
    expect(screen.getByRole('link', { name: /今日翻訳したフレーズ/ })).toHaveAttribute(
      'href',
      '/entries?added=today',
    )

    await user.click(screen.getByRole('link', { name: '7日以内' }))
    expect(
      await screen.findByRole('heading', { name: '7日以内に登録した単語' }),
    ).toBeInTheDocument()
  })

  it('switches between the board and a searchable list', async () => {
    renderWithQuery(<VocabListPage />, { route: '/vocab?kind=word' })

    const views = await screen.findByRole('navigation', { name: '表示' })
    expect(within(views).getByRole('link', { name: 'ボード' })).toHaveAttribute(
      'aria-current',
      'page',
    )
    expect(within(views).getByRole('link', { name: '一覧' })).toHaveAttribute(
      'href',
      '/vocab?kind=word&view=list',
    )
    expect(screen.queryByRole('searchbox')).not.toBeInTheDocument()
  })

  it('studies the same words', async () => {
    renderWithQuery(<VocabListPage />, { route: '/vocab?cefr=B1&tag_id=2' })

    expect(await screen.findByRole('link', { name: 'この単語を学習する' })).toHaveAttribute(
      'href',
      '/study?cefr=B1&tag_id=2',
    )
  })
})

describe('VocabListPage list', () => {
  it('lists the words of the chosen level with meaning and level', async () => {
    renderWithQuery(<VocabListPage />, { route: '/vocab?cefr=A1&view=list' })

    expect(await screen.findByRole('heading', { name: 'CEFR A1' })).toBeInTheDocument()
    expect(listVocab).toHaveBeenCalledWith(expect.objectContaining({ cefr: 'A1' }))
    const row = await screen.findByRole('link', { name: /hungry/ })
    expect(row).toHaveAttribute('href', '/vocab/5')
    expect(row).toHaveTextContent('おなかがすいた')
    expect(row).toHaveTextContent('A1')
    expect(screen.getByText('1件')).toBeInTheDocument()
  })

  it('titles a scene list with the tag name', async () => {
    renderWithQuery(<VocabListPage />, { route: '/vocab?tag_id=1&view=list' })

    expect(await screen.findByRole('heading', { name: '日常' })).toBeInTheDocument()
    expect(listVocab).toHaveBeenCalledWith(expect.objectContaining({ tagId: 1 }))
  })

  it.each([
    ['/vocab?kind=word&view=list', 'すべての単語', { kind: 'word' }],
    ['/vocab?kind=idiom&view=list', '熟語・句動詞', { kind: 'idiom' }],
    ['/vocab?cefr=none&view=list', 'レベル未判定', { cefr: 'none' }],
  ])('titles %s as %s', async (route, title, params) => {
    renderWithQuery(<VocabListPage />, { route })

    expect(await screen.findByRole('heading', { name: title })).toBeInTheDocument()
    expect(listVocab).toHaveBeenCalledWith(expect.objectContaining(params))
  })

  it('searches within the list', async () => {
    const user = userEvent.setup()
    renderWithQuery(<VocabListPage />, { route: '/vocab?kind=word&view=list' })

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
    renderWithQuery(<VocabListPage />, { route: '/vocab?kind=word&view=list' })

    const row = await screen.findByRole('link', { name: /hungry/ })
    expect(row).toHaveTextContent('意味は未登録')
    expect(row).toHaveTextContent('未判定')
  })

  it('says so when the list is empty', async () => {
    vi.mocked(listVocab).mockResolvedValue({ items: [], total: 0, page: 1, page_size: 50 })
    renderWithQuery(<VocabListPage />, { route: '/vocab?cefr=C2&view=list' })

    expect(await screen.findByText('まだ単語がありません。')).toBeInTheDocument()
  })

  it('pages through long lists', async () => {
    vi.mocked(listVocab).mockResolvedValue({ items: [hungry], total: 120, page: 1, page_size: 50 })
    const user = userEvent.setup()
    renderWithQuery(<VocabListPage />, { route: '/vocab?kind=word&view=list' })

    await user.click(await screen.findByRole('button', { name: '次へ' }))

    expect(listVocab).toHaveBeenLastCalledWith(expect.objectContaining({ page: 2 }))
  })
})
