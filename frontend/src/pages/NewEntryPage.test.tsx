import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { suggestExpressions } from '../api/ai'
import { ApiError } from '../api/client'
import { createEntry } from '../api/entries'
import { renderWithQuery } from '../test/render'
import type { SuggestResponse } from '../types/ai'
import type { EntryDetail } from '../types/entry'
import { NewEntryPage } from './NewEntryPage'

vi.mock('../api/ai')
vi.mock('../api/entries')

const suggestion: SuggestResponse = {
  expressions: [
    {
      english_text: "He's getting on my nerves.",
      formality: 'casual',
      nuance: '苛立ちが蓄積している感じ',
      example_sentence: 'That guy is really getting on my nerves lately.',
      example_translation: 'あいつ最近マジでむかつくんだよね',
    },
    {
      english_text: "He's so annoying.",
      formality: 'neutral',
      nuance: '角が立ちにくい言い方',
      example_sentence: "Honestly, he's so annoying.",
      example_translation: '正直、マジでむかつく',
    },
  ],
  duplicate_candidates: [],
  model: 'claude-haiku-4-5',
  usage: { input_tokens: 1, output_tokens: 1 },
}

function setup() {
  renderWithQuery(
    <Routes>
      <Route path="/new" element={<NewEntryPage />} />
      <Route path="/entries/:id" element={<p>detail page</p>} />
    </Routes>,
    { route: '/new' },
  )
  return userEvent.setup()
}

afterEach(() => {
  vi.resetAllMocks()
})

describe('NewEntryPage', () => {
  it('requires japanese text before asking the AI', async () => {
    const user = setup()

    await user.click(screen.getByRole('button', { name: 'AIに提案してもらう' }))

    expect(await screen.findByText('日本語を入力してください')).toBeInTheDocument()
    expect(suggestExpressions).not.toHaveBeenCalled()
  })

  it('shows AI suggestions unselected by default', async () => {
    vi.mocked(suggestExpressions).mockResolvedValue(suggestion)
    const user = setup()

    await user.type(screen.getByLabelText('日本語'), ' あいつマジむかつく ')
    await user.click(screen.getByRole('button', { name: 'AIに提案してもらう' }))

    expect(suggestExpressions).toHaveBeenCalledWith('あいつマジむかつく')
    const checkbox = await screen.findByRole('checkbox', { name: "He's getting on my nerves." })
    expect(checkbox).not.toBeChecked()
  })

  it('saves only the selected suggestions and opens the detail page', async () => {
    vi.mocked(suggestExpressions).mockResolvedValue(suggestion)
    vi.mocked(createEntry).mockResolvedValue({ id: 42 } as EntryDetail)
    const user = setup()

    await user.type(screen.getByLabelText('日本語'), 'あいつマジむかつく')
    await user.click(screen.getByRole('button', { name: 'AIに提案してもらう' }))
    await user.click(await screen.findByRole('checkbox', { name: "He's so annoying." }))
    await user.click(screen.getByRole('button', { name: '登録する' }))

    await waitFor(() =>
      expect(createEntry).toHaveBeenCalledWith({
        type: 'phrase',
        japanese_text: 'あいつマジむかつく',
        note: null,
        expressions: [
          {
            english_text: "He's so annoying.",
            formality: 'neutral',
            nuance: '角が立ちにくい言い方',
            source: 'ai',
            example_sentences: [
              {
                english_sentence: "Honestly, he's so annoying.",
                japanese_translation: '正直、マジでむかつく',
              },
            ],
          },
        ],
      }),
    )
    expect(await screen.findByText('detail page')).toBeInTheDocument()
  })

  it('adds a manually written expression alongside AI ones', async () => {
    vi.mocked(createEntry).mockResolvedValue({ id: 1 } as EntryDetail)
    const user = setup()

    await user.type(screen.getByLabelText('日本語'), '疲れた')
    await user.type(screen.getByLabelText('自分で書いた英語（任意）'), "I'm beat.")
    await user.selectOptions(screen.getByLabelText('フォーマル度'), 'slang')
    await user.click(screen.getByRole('button', { name: '登録する' }))

    await waitFor(() =>
      expect(createEntry).toHaveBeenCalledWith(
        expect.objectContaining({
          expressions: [{ english_text: "I'm beat.", formality: 'slang', source: 'manual' }],
        }),
      ),
    )
  })

  it('requires at least one English expression before saving', async () => {
    vi.mocked(suggestExpressions).mockResolvedValue(suggestion)
    const user = setup()

    await user.type(screen.getByLabelText('日本語'), '疲れた')
    await user.click(screen.getByRole('button', { name: 'AIに提案してもらう' }))
    await screen.findByRole('checkbox', { name: "He's so annoying." })
    await user.click(screen.getByRole('button', { name: '登録する' }))

    expect(
      await screen.findByText('AIの候補を1つ以上選ぶか、英語を入力してください'),
    ).toBeInTheDocument()
    expect(createEntry).not.toHaveBeenCalled()
  })

  it('shows the error when the AI request fails', async () => {
    vi.mocked(suggestExpressions).mockRejectedValue(
      new ApiError(502, 'AI_PROVIDER_ERROR', 'AIの呼び出しに失敗しました'),
    )
    const user = setup()

    await user.type(screen.getByLabelText('日本語'), '疲れた')
    await user.click(screen.getByRole('button', { name: 'AIに提案してもらう' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('AIの呼び出しに失敗しました')
  })

  it('shows the error and stays on the page when saving fails', async () => {
    vi.mocked(createEntry).mockRejectedValue(
      new ApiError(422, 'VALIDATION_ERROR', 'リクエストの形式が正しくありません'),
    )
    const user = setup()

    await user.type(screen.getByLabelText('日本語'), '疲れた')
    await user.type(screen.getByLabelText('自分で書いた英語（任意）'), "I'm beat.")
    await user.click(screen.getByRole('button', { name: '登録する' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('リクエストの形式が正しくありません')
    expect(screen.getByLabelText('日本語')).toHaveValue('疲れた')
  })
})
