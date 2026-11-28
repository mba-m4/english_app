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
          last_studied: null,
          misses: 0,
          added_at: '2026-11-01T00:00:00',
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
          last_studied: null,
          misses: 0,
          added_at: '2026-11-01T00:00:00',
        },
      ],
      remembered: [],
    },
  })
})

afterEach(() => {
  localStorage.clear()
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
  })

  it('shows 20 cards per column and the rest on request', async () => {
    const user = userEvent.setup()
    const many = Array.from({ length: 25 }, (_, i) => ({
      vocab_id: 100 + i,
      kind: 'word' as const,
      headword: `word${i}`,
      cefr: null,
      meanings: [],
      retention: null,
      due_date: null,
      last_studied: null,
      misses: 0,
      added_at: '2026-11-01T00:00:00',
    }))
    vi.mocked(getStudyBoard).mockResolvedValue({
      columns: { new: many, forgotten: [], learning: [], remembered: [] },
    })
    renderWithQuery(<VocabListPage />, { route: '/vocab' })

    const unstudied = await screen.findByRole('region', { name: '未学習' })
    expect(unstudied).toHaveTextContent('25件')
    expect(within(unstudied).getAllByRole('link')).toHaveLength(20)

    await user.click(within(unstudied).getByRole('button', { name: 'さらに表示（残り5件）' }))
    expect(within(unstudied).getAllByRole('link')).toHaveLength(25)
    expect(within(unstudied).queryByRole('button', { name: /さらに表示/ })).not.toBeInTheDocument()
  })

  it('keeps cards to the word itself: the state is changed by dragging or on the word page', async () => {
    renderWithQuery(<VocabListPage />, { route: '/vocab' })

    expect(await screen.findByRole('link', { name: /hungry/ })).toBeInTheDocument()
    const unstudied = screen.getByRole('region', { name: '未学習' })
    expect(within(unstudied).queryByRole('combobox')).not.toBeInTheDocument()
  })

  it('picks one column at a time with tabs on a phone', async () => {
    const user = userEvent.setup()
    renderWithQuery(<VocabListPage />, { route: '/vocab' })

    const tabs = await screen.findByRole('tablist', { name: '学習状況' })
    const learningTab = within(tabs).getByRole('tab', { name: '覚えかけ 1件' })
    expect(within(tabs).getByRole('tab', { name: '未学習 1件' })).toHaveAttribute(
      'aria-selected',
      'true',
    )
    await user.click(learningTab)
    expect(learningTab).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByRole('region', { name: '覚えかけ' })).toHaveAttribute(
      'data-selected',
      'true',
    )
    expect(screen.getByRole('region', { name: '未学習' })).toHaveAttribute('data-selected', 'false')
  })

  it('narrows the board as you type, by headword or meaning', async () => {
    const user = userEvent.setup()
    renderWithQuery(<VocabListPage />, { route: '/vocab' })

    const search = await screen.findByRole('searchbox', { name: '単語を検索' })
    await user.type(search, 'sl')

    const tabs = screen.getByRole('tablist', { name: '学習状況' })
    expect(within(tabs).getByRole('tab', { name: '未学習 0件' })).toBeInTheDocument()
    // The open tab had no hits, so the one that has them opens.
    expect(within(tabs).getByRole('tab', { name: '覚えかけ 1件' })).toHaveAttribute(
      'aria-selected',
      'true',
    )
    expect(screen.queryByRole('link', { name: /hungry/ })).not.toBeInTheDocument()
    const sleepy = screen.getByRole('link', { name: /sleepy/ })
    expect(within(sleepy).getByText('sl', { selector: 'mark' })).toBeInTheDocument()

    await user.clear(search)
    await user.type(search, '眠')
    expect(screen.getByRole('link', { name: /sleepy/ })).toBeInTheDocument()

    await user.type(search, '{Escape}')
    expect(search).toHaveValue('')
    expect(screen.getByRole('link', { name: /hungry/ })).toBeInTheDocument()
  })

  it('says so when no word matches', async () => {
    const user = userEvent.setup()
    renderWithQuery(<VocabListPage />, { route: '/vocab' })

    await user.type(await screen.findByRole('searchbox', { name: '単語を検索' }), 'zzz')
    expect(screen.getByText('「zzz」に一致する単語はありません')).toBeInTheDocument()
  })

  it('jumps to the search box with the / key', async () => {
    const user = userEvent.setup()
    renderWithQuery(<VocabListPage />, { route: '/vocab' })

    const search = await screen.findByRole('searchbox', { name: '単語を検索' })
    await user.keyboard('/')
    expect(search).toHaveFocus()
    expect(search).toHaveValue('')
  })

  it('sorts the cards with the order picker and remembers the choice', async () => {
    const user = userEvent.setup()
    const word = (id: number, headword: string, misses: number) => ({
      vocab_id: id,
      kind: 'word' as const,
      headword,
      cefr: null,
      meanings: [],
      retention: null,
      due_date: null,
      last_studied: null,
      misses,
      added_at: '2026-11-01T00:00:00',
    })
    vi.mocked(getStudyBoard).mockResolvedValue({
      columns: {
        new: [word(1, 'banana', 0), word(2, 'apple', 3), word(3, 'cherry', 1)],
        forgotten: [],
        learning: [],
        remembered: [],
      },
    })
    const { unmount } = renderWithQuery(<VocabListPage />, { route: '/vocab' })
    const headwords = async () =>
      within(await screen.findByRole('region', { name: '未学習' }))
        .getAllByRole('link')
        .map((l) => l.textContent?.replace(/A1|A2|B1|B2|C1|C2|未判定|意味は未登録/g, '').trim())

    expect(await headwords()).toEqual(['banana', 'apple', 'cherry'])
    await user.selectOptions(screen.getByRole('combobox', { name: '並べ替え' }), '名前順（A→Z）')
    expect(await headwords()).toEqual(['apple', 'banana', 'cherry'])
    await user.selectOptions(screen.getByRole('combobox', { name: '並べ替え' }), 'よく間違える順')
    expect(await headwords()).toEqual(['apple', 'cherry', 'banana'])

    unmount()
    renderWithQuery(<VocabListPage />, { route: '/vocab' })
    expect(await screen.findByRole('combobox', { name: '並べ替え' })).toHaveDisplayValue(
      'よく間違える順',
    )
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
    ['/vocab?view=list', 'すべての単語・熟語', {}],
    ['/vocab?kind=word&view=list', '単語（熟語を除く）', { kind: 'word' }],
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
