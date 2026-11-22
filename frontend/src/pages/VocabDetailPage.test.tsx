import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { moveBoardCard } from '../api/study'
import { listTags } from '../api/tags'
import { deleteVocab, getVocab, updateVocab } from '../api/vocab'
import { renderWithQuery } from '../test/render'
import { hungryDetail } from '../test/vocabFixtures'
import { VocabDetailPage } from './VocabDetailPage'

vi.mock('../api/vocab')
vi.mock('../api/tags')
vi.mock('../api/study')

function setup() {
  renderWithQuery(
    <Routes>
      <Route path="/vocab/:id" element={<VocabDetailPage />} />
      <Route path="/vocab" element={<p>vocab list</p>} />
    </Routes>,
    { route: '/vocab/5' },
  )
  return userEvent.setup()
}

beforeEach(() => {
  vi.mocked(getVocab).mockResolvedValue(hungryDetail)
  vi.mocked(updateVocab).mockResolvedValue(hungryDetail)
  vi.mocked(listTags).mockResolvedValue([
    { id: 1, name: '日常', color: '#2F6E58', entry_count: 3, vocab_count: 0 },
    { id: 2, name: '旅行', color: '#2F6E58', entry_count: 0, vocab_count: 0 },
  ])
})

afterEach(() => {
  vi.resetAllMocks()
  vi.restoreAllMocks()
})

describe('VocabDetailPage', () => {
  it('explains the word with the phrase it was looked up in', async () => {
    setup()

    expect(await screen.findByRole('heading', { name: 'hungry' })).toBeInTheDocument()
    expect(screen.getByText('おなかがすいた')).toBeInTheDocument()
    expect(screen.getByText('adjective')).toBeInTheDocument()
    const phrases = screen.getByRole('region', { name: '調べたフレーズ' })
    expect(phrases).toHaveTextContent("I'm so hungry.")
    expect(phrases).toHaveTextContent('おなかすいた')
    expect(phrases).toHaveTextContent("I'm so hungry I could eat a horse.")
    expect(phrases).toHaveTextContent('おなかペコペコ')
    expect(screen.getByRole('link', { name: /I'm so hungry\./ })).toHaveAttribute(
      'href',
      '/entries/12',
    )
  })

  it('shows and changes the learning state', async () => {
    const user = setup()
    vi.mocked(moveBoardCard).mockResolvedValue({} as never)

    const states = await screen.findByRole('group', { name: '学習状況' })
    expect(within(states).getByRole('button', { name: '未学習' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    vi.mocked(getVocab).mockResolvedValue({ ...hungryDetail, recall_state: 'remembered' })
    await user.click(within(states).getByRole('button', { name: '覚えた' }))

    expect(moveBoardCard).toHaveBeenCalledWith(5, 'remembered')
    await waitFor(() =>
      expect(within(states).getByRole('button', { name: '覚えた' })).toHaveAttribute(
        'aria-pressed',
        'true',
      ),
    )
  })

  it('changes the level', async () => {
    const user = setup()

    await user.selectOptions(await screen.findByLabelText('CEFRレベル'), 'B1')

    await waitFor(() => expect(updateVocab).toHaveBeenCalledWith(5, { cefr: 'B1' }))
  })

  it('clears the level back to undetermined', async () => {
    const user = setup()

    await user.selectOptions(await screen.findByLabelText('CEFRレベル'), '')

    await waitFor(() => expect(updateVocab).toHaveBeenCalledWith(5, { cefr: null }))
  })

  it('changes the scenes', async () => {
    const user = setup()

    await user.click(await screen.findByRole('button', { name: '旅行', pressed: false }))

    await waitFor(() => expect(updateVocab).toHaveBeenCalledWith(5, { tag_ids: [1, 2] }))
  })

  it('deletes the word after confirming', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    vi.mocked(deleteVocab).mockResolvedValue()
    const user = setup()

    await user.click(await screen.findByRole('button', { name: 'この単語を削除' }))

    await waitFor(() => expect(deleteVocab).toHaveBeenCalledWith(5))
    expect(await screen.findByText('vocab list')).toBeInTheDocument()
  })

  it('keeps the word when deletion is cancelled', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(false)
    const user = setup()

    await user.click(await screen.findByRole('button', { name: 'この単語を削除' }))

    expect(deleteVocab).not.toHaveBeenCalled()
  })

  it('shows an error for an unknown word', async () => {
    vi.mocked(getVocab).mockRejectedValue(new Error('指定された単語が見つかりません'))
    setup()

    expect(await screen.findByRole('alert')).toHaveTextContent('指定された単語が見つかりません')
  })
})
