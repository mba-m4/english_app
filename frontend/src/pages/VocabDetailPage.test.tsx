import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { moveBoardCard } from '../api/study'
import { listTags } from '../api/tags'
import { deleteVocab, explainVocab, getVocab, updateVocab } from '../api/vocab'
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
  vi.unstubAllGlobals()
  vi.resetAllMocks()
  vi.restoreAllMocks()
})

const explanation = {
  point: '空腹の「おなかすいた」',
  usage: 'be hungry の形で',
  look_alikes: [{ word: 'angry', note: '「怒った」。綴りが似ている' }],
  related: [{ expression: 'starving', note: 'もっと強い' }],
}

describe('VocabDetailPage', () => {
  it('names the IELTS topics the word belongs to', async () => {
    vi.mocked(getVocab).mockResolvedValue({
      ...hungryDetail,
      tags: [{ id: 21, name: '健康', color: '#2F6E58', kind: 'ielts' }],
    })
    setup()

    expect(await screen.findByRole('link', { name: '健康' })).toHaveAttribute(
      'href',
      '/vocab?tag_id=21',
    )
  })

  it('shows the saved AI explanation without asking the AI', async () => {
    vi.mocked(getVocab).mockResolvedValue({ ...hungryDetail, explanation })
    setup()

    const section = await screen.findByRole('region', { name: 'AIの解説' })
    expect(section).toHaveTextContent('空腹の「おなかすいた」')
    expect(section).toHaveTextContent('angry')
    expect(section).toHaveTextContent('starving')
    expect(explainVocab).not.toHaveBeenCalled()
  })

  it('asks the AI for an explanation only when told to', async () => {
    vi.mocked(explainVocab).mockResolvedValue({ ...explanation, cached: false })
    const user = setup()

    await user.click(await screen.findByRole('button', { name: 'AIに解説を作ってもらう' }))

    expect(explainVocab).toHaveBeenCalledWith(5)
    expect(await screen.findByRole('region', { name: 'AIの解説' })).toHaveTextContent(
      '空腹の「おなかすいた」',
    )
    expect(screen.queryByRole('button', { name: 'AIに解説を作ってもらう' })).toBeNull()
  })

  it('shows how the word is pronounced', async () => {
    vi.mocked(getVocab).mockResolvedValue({ ...hungryDetail, ipa: 'ˈhʌŋɡri' })
    setup()

    expect(await screen.findByLabelText('発音記号')).toHaveTextContent('/ˈhʌŋɡri/')
  })

  it('explains the word with the phrase it was looked up in', async () => {
    vi.stubGlobal('speechSynthesis', { speak: vi.fn(), cancel: vi.fn() })
    setup()

    expect(await screen.findByRole('heading', { name: 'hungry' })).toBeInTheDocument()
    expect(screen.getByText('おなかがすいた')).toBeInTheDocument()
    expect(screen.getByText('adjective')).toBeInTheDocument()
    // The translated phrase and its examples, as one list of example sentences.
    const examples = screen.getByRole('region', { name: '例文' })
    expect(examples).toHaveTextContent("I'm so hungry.")
    expect(examples).toHaveTextContent('おなかすいた')
    expect(examples).toHaveTextContent("I'm so hungry I could eat a horse.")
    expect(examples).toHaveTextContent('おなかペコペコ')
    expect(within(examples).getAllByRole('link', { name: '翻訳' })[0]).toHaveAttribute(
      'href',
      '/entries/12',
    )
    // Every sentence can be read aloud, and the word is marked in it.
    expect(within(examples).getAllByRole('button', { name: /を読み上げ/ })).toHaveLength(2)
    expect(within(examples).getAllByText('hungry', { selector: 'strong' })).toHaveLength(2)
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

  it('shows the sentences the word came up in while chatting', async () => {
    vi.mocked(getVocab).mockResolvedValue({
      ...hungryDetail,
      contexts: [
        {
          id: 1,
          english_sentence: "I'm starving, let's grab lunch.",
          japanese_translation: '腹ぺこ、昼ごはん行こう。',
          source: 'chat',
          conversation_id: 3,
        },
        {
          id: 2,
          english_sentence: 'Are you hungry yet?',
          japanese_translation: 'もうお腹すいた？',
          source: 'mcp',
          conversation_id: null,
        },
      ],
    })
    setup()

    const examples = await screen.findByRole('region', { name: '例文' })
    const items = within(examples).getAllByRole('listitem')
    // Chat sentences come first, before the translated phrase.
    expect(items[0]).toHaveTextContent("I'm starving, let's grab lunch.")
    expect(items[0]).toHaveTextContent('腹ぺこ、昼ごはん行こう。')
    expect(within(items[0]).getByRole('link', { name: '会話' })).toHaveAttribute('href', '/chat/3')
    expect(items[1]).toHaveTextContent('Are you hungry yet?')
    expect(items[1]).toHaveTextContent('Claude')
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
