import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  createConversation,
  deleteConversation,
  dismissCandidate,
  getConversation,
  listConversations,
  registerCandidate,
  sendMessage,
} from '../api/chat'
import { ApiError } from '../api/client'
import { renderWithQuery } from '../test/render'
import type { ChatMessage, Conversation, WordCandidate } from '../types/chat'
import { CARDS_REQUEST, ChatPage } from './ChatPage'

vi.mock('../api/chat')

const card = (id: number, headword: string, extra: Partial<WordCandidate> = {}): WordCandidate => ({
  id,
  kind: 'word',
  headword,
  part_of_speech: '動詞',
  meaning_ja: `${headword}の意味`,
  cefr: 'B2',
  example_sentence: `I ${headword} it.`,
  example_translation: 'それを〜する。',
  status: 'pending',
  vocab_id: null,
  ...extra,
})

const message = (
  id: number,
  role: ChatMessage['role'],
  content: string,
  candidates: WordCandidate[] = [],
): ChatMessage => ({ id, role, content, created_at: '2026-11-23T01:00:00', candidates })

const work: Conversation = {
  id: 1,
  title: '明日の仕事まじだるい',
  updated_at: '2026-11-23T01:00:00',
  messages: [
    message(1, 'user', '明日の仕事まじだるい'),
    message(2, 'assistant', "I'm dreading tomorrow's work. って言えるよ", [
      card(10, 'dread'),
      card(11, 'migrate'),
    ]),
  ],
}

function setup(route: string) {
  renderWithQuery(
    <Routes>
      <Route path="/chat" element={<ChatPage />} />
      <Route path="/chat/:id" element={<ChatPage />} />
    </Routes>,
    { route },
  )
  return userEvent.setup()
}

beforeEach(() => {
  vi.mocked(listConversations).mockResolvedValue([
    { id: 1, title: '明日の仕事まじだるい', updated_at: '2026-11-23T01:00:00' },
    { id: 2, title: 'freak out の意味', updated_at: '2026-11-22T10:00:00' },
  ])
  vi.mocked(getConversation).mockResolvedValue(work)
})

afterEach(() => {
  vi.resetAllMocks()
  vi.restoreAllMocks()
})

describe('ChatPage', () => {
  it('lists the conversations and starts a new one', async () => {
    vi.mocked(createConversation).mockResolvedValue({
      id: 3,
      title: '新しい会話',
      updated_at: '2026-11-23T02:00:00',
      messages: [],
    })
    vi.mocked(getConversation).mockResolvedValue({
      id: 3,
      title: '新しい会話',
      updated_at: '2026-11-23T02:00:00',
      messages: [],
    })
    const user = setup('/chat')

    const list = await screen.findByRole('navigation', { name: '会話の一覧' })
    expect(await within(list).findByRole('link', { name: /明日の仕事まじだるい/ })).toHaveAttribute(
      'href',
      '/chat/1',
    )
    await user.click(screen.getByRole('button', { name: '新しい会話' }))

    expect(createConversation).toHaveBeenCalled()
    expect(await screen.findByRole('textbox', { name: 'メッセージ' })).toBeInTheDocument()
  })

  it('shows the conversation with the word cards the AI proposed', async () => {
    setup('/chat/1')

    expect(await screen.findByText('明日の仕事まじだるい', { selector: 'p' })).toBeInTheDocument()
    expect(screen.getByText(/I'm dreading tomorrow's work/)).toBeInTheDocument()
    const dread = screen.getByRole('article', { name: 'dread' })
    expect(dread).toHaveTextContent('dreadの意味')
    expect(dread).toHaveTextContent('I dread it.')
    expect(dread).toHaveTextContent('B2')
  })

  it('sends a message with Enter and shows the reply', async () => {
    vi.mocked(sendMessage).mockResolvedValue([
      message(3, 'user', 'イワシはシステム名'),
      message(4, 'assistant', 'なるほど、新しいシステムね'),
    ])
    const user = setup('/chat/1')

    const box = await screen.findByRole('textbox', { name: 'メッセージ' })
    vi.mocked(getConversation).mockResolvedValue({
      ...work,
      messages: [
        ...work.messages,
        message(3, 'user', 'イワシはシステム名'),
        message(4, 'assistant', 'なるほど、新しいシステムね'),
      ],
    })
    await user.type(box, 'イワシはシステム名{Enter}')

    expect(sendMessage).toHaveBeenCalledWith(1, 'イワシはシステム名')
    expect(await screen.findByText('なるほど、新しいシステムね')).toBeInTheDocument()
    expect(box).toHaveValue('')
  })

  it('asks for word cards with one button', async () => {
    vi.mocked(sendMessage).mockResolvedValue([
      message(3, 'user', CARDS_REQUEST),
      message(4, 'assistant', '候補を出しました', [card(12, 'zone out')]),
    ])
    const user = setup('/chat/1')

    await user.click(await screen.findByRole('button', { name: '単語カードを作る' }))

    expect(sendMessage).toHaveBeenCalledWith(1, CARDS_REQUEST)
    expect(await screen.findByRole('article', { name: 'zone out' })).toBeInTheDocument()
  })

  it('offers word cards only once there is something to make them from', async () => {
    vi.mocked(getConversation).mockResolvedValue({ ...work, messages: [] })
    setup('/chat/1')

    await screen.findByRole('textbox', { name: 'メッセージ' })
    expect(screen.queryByRole('button', { name: '単語カードを作る' })).not.toBeInTheDocument()
  })

  it('makes a new line with Shift+Enter instead of sending', async () => {
    const user = setup('/chat/1')

    const box = await screen.findByRole('textbox', { name: 'メッセージ' })
    await user.type(box, '一行目{Shift>}{Enter}{/Shift}二行目')

    expect(sendMessage).not.toHaveBeenCalled()
    expect(box).toHaveValue('一行目\n二行目')
  })

  it('keeps the draft when the AI fails', async () => {
    vi.mocked(sendMessage).mockRejectedValue(
      new ApiError(502, 'AI_PROVIDER_ERROR', 'AIの呼び出しに失敗しました'),
    )
    const user = setup('/chat/1')

    const box = await screen.findByRole('textbox', { name: 'メッセージ' })
    await user.type(box, 'hello')
    await user.click(screen.getByRole('button', { name: '送信' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('AIの呼び出しに失敗しました')
    expect(box).toHaveValue('hello')
  })

  it('registers a proposed word and links to it', async () => {
    vi.mocked(registerCandidate).mockResolvedValue(
      card(10, 'dread', { status: 'registered', vocab_id: 42 }),
    )
    const user = setup('/chat/1')

    const dread = await screen.findByRole('article', { name: 'dread' })
    await user.click(within(dread).getByRole('button', { name: '登録' }))

    expect(registerCandidate).toHaveBeenCalledWith(10)
    expect(await within(dread).findByRole('link', { name: '登録済み' })).toHaveAttribute(
      'href',
      '/vocab/42',
    )
  })

  it('passes on a word', async () => {
    vi.mocked(dismissCandidate).mockResolvedValue(card(11, 'migrate', { status: 'dismissed' }))
    const user = setup('/chat/1')

    const migrate = await screen.findByRole('article', { name: 'migrate' })
    await user.click(within(migrate).getByRole('button', { name: 'いらない' }))

    expect(dismissCandidate).toHaveBeenCalledWith(11)
    expect(await within(migrate).findByText('見送り')).toBeInTheDocument()
  })

  it('registers every pending word of a reply at once', async () => {
    vi.mocked(registerCandidate).mockImplementation(async (id) =>
      card(id, id === 10 ? 'dread' : 'migrate', { status: 'registered', vocab_id: id + 100 }),
    )
    const user = setup('/chat/1')

    await user.click(await screen.findByRole('button', { name: 'すべて登録（2語）' }))

    await waitFor(() => expect(registerCandidate).toHaveBeenCalledTimes(2))
    expect(registerCandidate).toHaveBeenCalledWith(10)
    expect(registerCandidate).toHaveBeenCalledWith(11)
  })

  it('deletes a conversation after confirming', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    vi.mocked(deleteConversation).mockResolvedValue(undefined)
    const user = setup('/chat/1')

    await user.click(await screen.findByRole('button', { name: 'この会話を削除' }))

    expect(deleteConversation).toHaveBeenCalledWith(1)
  })
})
