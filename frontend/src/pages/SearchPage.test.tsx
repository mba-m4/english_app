import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { lookUpWord } from '../api/ai'
import { addExpressions, createEntry, findDuplicates } from '../api/entries'
import { listVocab } from '../api/vocab'
import { renderWithQuery } from '../test/render'
import { hungry } from '../test/vocabFixtures'
import type { WordDescription } from '../types/ai'
import type { EntryDetail } from '../types/entry'
import { SearchPage } from './SearchPage'

vi.mock('../api/ai')
vi.mock('../api/entries')
vi.mock('../api/vocab')

const reservation: WordDescription = {
  headword: 'reservation',
  kind: 'word',
  cefr: 'B1',
  japanese_text: '予約',
  meanings: [{ part_of_speech: 'noun', meaning_ja: '予約' }],
  explanation: 'bookingとほぼ同じ意味',
  examples: [
    { english_sentence: 'I made a reservation for two.', japanese_translation: '2名で予約した' },
  ],
  vocabulary: [],
  model: 'm',
  usage: { input_tokens: 1, output_tokens: 1 },
  vocab_id: null,
}

const empty = { items: [], total: 0, page: 1, page_size: 50 }

function setup(route = '/search?q=reservation') {
  renderWithQuery(
    <Routes>
      <Route path="/search" element={<SearchPage />} />
      <Route path="/vocab/:id" element={<p>word page</p>} />
    </Routes>,
    { route },
  )
  return userEvent.setup()
}

beforeEach(() => {
  vi.mocked(listVocab).mockResolvedValue(empty)
  vi.mocked(lookUpWord).mockResolvedValue(reservation)
  vi.mocked(findDuplicates).mockResolvedValue([])
})

afterEach(() => {
  vi.resetAllMocks()
})

describe('SearchPage', () => {
  it('searches the word book for the query in the URL', async () => {
    vi.mocked(listVocab).mockResolvedValue({ ...empty, items: [hungry], total: 1 })
    setup('/search?q=hungry')

    expect(screen.getByRole('searchbox', { name: '単語を検索' })).toHaveValue('hungry')
    const link = await screen.findByRole('link', { name: /hungry/ })
    expect(link).toHaveAttribute('href', '/vocab/5')
    expect(listVocab).toHaveBeenCalledWith({ query: 'hungry', pageSize: 20 })
    // The word itself is in the word book, so there is nothing to generate.
    expect(screen.queryByRole('button', { name: 'AIで生成' })).not.toBeInTheDocument()
  })

  it('searches again when a new word is entered', async () => {
    const user = setup('/search')

    await user.type(screen.getByRole('searchbox', { name: '単語を検索' }), 'airport{Enter}')

    await waitFor(() =>
      expect(listVocab).toHaveBeenLastCalledWith({ query: 'airport', pageSize: 20 }),
    )
  })

  it('offers AI generation when the word is not in the word book', async () => {
    setup()

    expect(await screen.findByText('「reservation」は単語帳にありません')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'AIで生成' })).toBeInTheDocument()
    expect(lookUpWord).not.toHaveBeenCalled()
  })

  it('previews the AI description before saving anything', async () => {
    const user = setup()

    await user.click(await screen.findByRole('button', { name: 'AIで生成' }))

    expect(lookUpWord).toHaveBeenCalledWith('reservation')
    const card = await screen.findByRole('region', { name: 'AIの説明' })
    expect(within(card).getByRole('heading', { name: 'reservation' })).toBeInTheDocument()
    expect(card).toHaveTextContent('B1')
    expect(card).toHaveTextContent('noun')
    expect(card).toHaveTextContent('予約')
    expect(card).toHaveTextContent('bookingとほぼ同じ意味')
    expect(card).toHaveTextContent('I made a reservation for two.')
    expect(card).toHaveTextContent('2名で予約した')
    expect(createEntry).not.toHaveBeenCalled()
  })

  it('saves the word and opens its page', async () => {
    vi.mocked(createEntry).mockResolvedValue({ id: 30 } as EntryDetail)
    const user = setup()
    await user.click(await screen.findByRole('button', { name: 'AIで生成' }))
    await screen.findByRole('region', { name: 'AIの説明' })
    vi.mocked(listVocab).mockResolvedValue({
      ...empty,
      items: [{ ...hungry, id: 41, headword: 'reservation' }],
      total: 1,
    })

    await user.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() =>
      expect(createEntry).toHaveBeenCalledWith(
        expect.objectContaining({ type: 'word', japanese_text: '予約' }),
      ),
    )
    expect(await screen.findByText('word page')).toBeInTheDocument()
  })

  it('adds to the phrase with the same Japanese instead of failing as a duplicate', async () => {
    vi.mocked(findDuplicates).mockResolvedValue([
      { entry_id: 7, japanese_text: '予約', similarity: 1 },
    ])
    vi.mocked(addExpressions).mockResolvedValue({ id: 7 } as EntryDetail)
    const user = setup()
    await user.click(await screen.findByRole('button', { name: 'AIで生成' }))
    await screen.findByRole('region', { name: 'AIの説明' })

    await user.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() =>
      expect(addExpressions).toHaveBeenCalledWith(7, [
        expect.objectContaining({ english_text: 'reservation' }),
      ]),
    )
    expect(createEntry).not.toHaveBeenCalled()
  })

  it('points at the word page when the AI finds it is already registered', async () => {
    vi.mocked(lookUpWord).mockResolvedValue({ ...reservation, vocab_id: 12 })
    const user = setup('/search?q=予約')

    await user.click(await screen.findByRole('button', { name: 'AIで生成' }))

    const card = await screen.findByRole('region', { name: 'AIの説明' })
    expect(within(card).getByRole('link', { name: '単語帳で見る' })).toHaveAttribute(
      'href',
      '/vocab/12',
    )
    expect(screen.queryByRole('button', { name: '保存' })).not.toBeInTheDocument()
  })
})
