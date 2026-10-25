import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Route, Routes } from 'react-router'
import { ApiError } from '../api/client'
import { suggestExpressions } from '../api/ai'
import { addExpressions, getEntry, updateEntry } from '../api/entries'
import { addExample } from '../api/examples'
import { deleteExpression, updateExpression } from '../api/expressions'
import { listTags } from '../api/tags'
import { renderWithQuery } from '../test/render'
import type { SuggestResponse } from '../types/ai'
import type { EntryDetail } from '../types/entry'
import { EntryDetailPage } from './EntryDetailPage'

vi.mock('../api/ai')
vi.mock('../api/entries')
vi.mock('../api/examples')
vi.mock('../api/expressions')
vi.mock('../api/tags')

const entry: EntryDetail = {
  id: 42,
  type: 'phrase',
  japanese_text: 'あいつマジむかつくんだよねー',
  note: '友達との会話で使う',
  tags: [],
  expressions: [
    {
      id: 101,
      english_text: "He's getting on my nerves.",
      formality: 'casual',
      nuance: '苛立ちが蓄積している感じ',
      source: 'ai',
      example_sentences: [
        {
          id: 501,
          english_sentence: 'That guy is really getting on my nerves lately.',
          japanese_translation: 'あいつ最近マジでむかつくんだよね',
        },
      ],
    },
    {
      id: 102,
      english_text: "He's so annoying.",
      formality: 'neutral',
      nuance: null,
      source: 'manual',
      example_sentences: [],
    },
  ],
  similar_entries: [],
  created_at: '2026-10-03T09:00:00Z',
  updated_at: '2026-10-03T09:00:00Z',
}

function renderAt(route: string) {
  renderWithQuery(
    <Routes>
      <Route path="/entries/:id" element={<EntryDetailPage />} />
    </Routes>,
    { route },
  )
}

beforeEach(() => {
  vi.mocked(listTags).mockResolvedValue([])
})

afterEach(() => {
  vi.resetAllMocks()
  vi.unstubAllGlobals()
})

describe('EntryDetailPage', () => {
  it('shows the entry with all expressions and example sentences', async () => {
    vi.mocked(getEntry).mockResolvedValue(entry)

    renderAt('/entries/42')

    expect(
      await screen.findByRole('heading', { name: 'あいつマジむかつくんだよねー' }),
    ).toBeInTheDocument()
    expect(getEntry).toHaveBeenCalledWith(42)
    expect(screen.getByText('友達との会話で使う')).toBeInTheDocument()

    const items = screen.getAllByRole('listitem')
    expect(items).toHaveLength(2)
    const first = within(items[0])
    expect(first.getByText("He's getting on my nerves.")).toBeInTheDocument()
    expect(first.getByText('casual')).toBeInTheDocument()
    expect(first.getByText('AI')).toBeInTheDocument()
    expect(first.getByText('苛立ちが蓄積している感じ')).toBeInTheDocument()
    expect(first.getByText('That guy is really getting on my nerves lately.')).toBeInTheDocument()
    expect(first.getByText('あいつ最近マジでむかつくんだよね')).toBeInTheDocument()
    expect(within(items[1]).getByText('手動')).toBeInTheDocument()
  })

  it('adds an example sentence and refetches the entry', async () => {
    vi.mocked(getEntry).mockResolvedValue(entry)
    vi.mocked(addExample).mockResolvedValue({
      id: 502,
      english_sentence: "He's so annoying, honestly.",
      japanese_translation: '正直うざい',
    })
    const user = userEvent.setup()
    renderAt('/entries/42')

    await user.click(
      await screen.findByRole('button', { name: "「He's so annoying.」に例文を追加" }),
    )
    await user.type(screen.getByLabelText('例文（英語）'), "He's so annoying, honestly.")
    await user.type(screen.getByLabelText('例文の訳'), '正直うざい')
    await user.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() =>
      expect(addExample).toHaveBeenCalledWith(102, {
        english_sentence: "He's so annoying, honestly.",
        japanese_translation: '正直うざい',
      }),
    )
    await waitFor(() => expect(getEntry).toHaveBeenCalledTimes(2))
  })

  it('adds an expression by hand and refetches the entry', async () => {
    vi.mocked(getEntry).mockResolvedValue(entry)
    vi.mocked(addExpressions).mockResolvedValue(entry)
    const user = userEvent.setup()
    renderAt('/entries/42')

    await user.click(await screen.findByRole('button', { name: '英語表現を手で追加' }))
    await user.type(screen.getByLabelText('英語'), 'He bugs me.')
    await user.selectOptions(screen.getByLabelText('フォーマル度'), 'slang')
    await user.type(screen.getByLabelText('ニュアンス'), '軽いイラつき')
    await user.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() =>
      expect(addExpressions).toHaveBeenCalledWith(42, [
        {
          english_text: 'He bugs me.',
          formality: 'slang',
          nuance: '軽いイラつき',
          source: 'manual',
        },
      ]),
    )
    await waitFor(() => expect(getEntry).toHaveBeenCalledTimes(2))
    expect(screen.queryByLabelText('英語')).not.toBeInTheDocument()
  })

  it('cancels adding an expression by hand', async () => {
    vi.mocked(getEntry).mockResolvedValue(entry)
    const user = userEvent.setup()
    renderAt('/entries/42')

    await user.click(await screen.findByRole('button', { name: '英語表現を手で追加' }))
    await user.click(screen.getByRole('button', { name: 'キャンセル' }))

    expect(screen.queryByLabelText('英語')).not.toBeInTheDocument()
    expect(addExpressions).not.toHaveBeenCalled()
  })

  it('offers to read expressions and examples aloud when the browser can speak', async () => {
    vi.stubGlobal('speechSynthesis', { speak: vi.fn(), cancel: vi.fn() })
    vi.mocked(getEntry).mockResolvedValue(entry)
    renderAt('/entries/42')

    expect(
      await screen.findByRole('button', { name: "「He's getting on my nerves.」を読み上げ" }),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('button', {
        name: '「That guy is really getting on my nerves lately.」を読み上げ',
      }),
    ).toBeInTheDocument()
  })

  it('shows a hint when the entry has no expressions yet', async () => {
    vi.mocked(getEntry).mockResolvedValue({ ...entry, expressions: [] })

    renderAt('/entries/42')

    expect(await screen.findByText(/英語表現はまだありません/)).toBeInTheDocument()
  })

  it('shows the entry tags', async () => {
    vi.mocked(getEntry).mockResolvedValue({
      ...entry,
      tags: [{ id: 3, name: '感情', color: '#2F6E58' }],
    })

    renderAt('/entries/42')

    const tags = await screen.findByRole('list', { name: 'タグ' })
    expect(within(tags).getByText('感情')).toBeInTheDocument()
  })

  it('links to similar entries', async () => {
    vi.mocked(getEntry).mockResolvedValue({
      ...entry,
      similar_entries: [{ entry_id: 58, japanese_text: 'イライラする', similarity: 0.81 }],
    })

    renderAt('/entries/42')

    const section = await screen.findByRole('region', { name: '類似フレーズ' })
    expect(within(section).getByRole('link', { name: 'イライラする' })).toHaveAttribute(
      'href',
      '/entries/58',
    )
  })

  it('omits the similar section when there are none', async () => {
    vi.mocked(getEntry).mockResolvedValue(entry)

    renderAt('/entries/42')

    await screen.findByRole('heading', { name: 'あいつマジむかつくんだよねー' })
    expect(screen.queryByRole('region', { name: '類似フレーズ' })).not.toBeInTheDocument()
  })

  it('links back to the list', async () => {
    vi.mocked(getEntry).mockResolvedValue(entry)

    renderAt('/entries/42')

    expect(await screen.findByRole('link', { name: '← 翻訳したフレーズへ戻る' })).toHaveAttribute(
      'href',
      '/entries',
    )
  })

  it('shows not-found message for a missing entry', async () => {
    vi.mocked(getEntry).mockRejectedValue(
      new ApiError(404, 'ENTRY_NOT_FOUND', '指定されたentryが見つかりません'),
    )

    renderAt('/entries/999')

    expect(await screen.findByRole('alert')).toHaveTextContent('指定されたentryが見つかりません')
  })

  it('deletes an expression after confirmation and reloads the entry', async () => {
    vi.stubGlobal(
      'confirm',
      vi.fn(() => true),
    )
    vi.mocked(getEntry).mockResolvedValue(entry)
    vi.mocked(deleteExpression).mockResolvedValue()
    const user = userEvent.setup()
    renderAt('/entries/42')

    await user.click(await screen.findByRole('button', { name: "「He's so annoying.」を削除" }))

    await waitFor(() => expect(deleteExpression).toHaveBeenCalledWith(102))
    await waitFor(() => expect(getEntry).toHaveBeenCalledTimes(2))
  })

  it('does not delete when confirmation is cancelled', async () => {
    vi.stubGlobal(
      'confirm',
      vi.fn(() => false),
    )
    vi.mocked(getEntry).mockResolvedValue(entry)
    const user = userEvent.setup()
    renderAt('/entries/42')

    await user.click(await screen.findByRole('button', { name: "「He's so annoying.」を削除" }))

    expect(deleteExpression).not.toHaveBeenCalled()
  })

  it('offers no delete button for the only expression', async () => {
    vi.mocked(getEntry).mockResolvedValue({ ...entry, expressions: [entry.expressions[0]] })

    renderAt('/entries/42')

    await screen.findByText("He's getting on my nerves.")
    expect(
      screen.queryByRole('button', { name: "「He's getting on my nerves.」を削除" }),
    ).not.toBeInTheDocument()
  })

  it('shows the error when deleting fails', async () => {
    vi.stubGlobal(
      'confirm',
      vi.fn(() => true),
    )
    vi.mocked(getEntry).mockResolvedValue(entry)
    vi.mocked(deleteExpression).mockRejectedValue(
      new ApiError(409, 'LAST_EXPRESSION', '最後の表現は削除できません'),
    )
    const user = userEvent.setup()
    renderAt('/entries/42')

    await user.click(await screen.findByRole('button', { name: "「He's so annoying.」を削除" }))

    expect(await screen.findByRole('alert')).toHaveTextContent('最後の表現は削除できません')
  })

  it('edits an expression in place and reloads the entry', async () => {
    vi.mocked(getEntry).mockResolvedValue(entry)
    vi.mocked(updateExpression).mockResolvedValue(entry.expressions[1])
    const user = userEvent.setup()
    renderAt('/entries/42')

    await user.click(await screen.findByRole('button', { name: "「He's so annoying.」を編集" }))
    const english = screen.getByLabelText('英語')
    await user.clear(english)
    await user.type(english, "He's such a pain.")
    await user.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() =>
      expect(updateExpression).toHaveBeenCalledWith(102, {
        english_text: "He's such a pain.",
        formality: 'neutral',
        nuance: null,
      }),
    )
    await waitFor(() => expect(getEntry).toHaveBeenCalledTimes(2))
    await waitFor(() => expect(screen.queryByLabelText('英語')).not.toBeInTheDocument())
  })

  it('closes the edit form on cancel without saving', async () => {
    vi.mocked(getEntry).mockResolvedValue(entry)
    const user = userEvent.setup()
    renderAt('/entries/42')

    await user.click(await screen.findByRole('button', { name: "「He's so annoying.」を編集" }))
    await user.click(screen.getByRole('button', { name: 'キャンセル' }))

    expect(screen.queryByLabelText('英語')).not.toBeInTheDocument()
    expect(updateExpression).not.toHaveBeenCalled()
  })

  it('keeps the form open and shows the error when saving fails', async () => {
    vi.mocked(getEntry).mockResolvedValue(entry)
    vi.mocked(updateExpression).mockRejectedValue(
      new ApiError(422, 'VALIDATION_ERROR', 'リクエストの形式が正しくありません'),
    )
    const user = userEvent.setup()
    renderAt('/entries/42')

    await user.click(await screen.findByRole('button', { name: "「He's so annoying.」を編集" }))
    await user.click(screen.getByRole('button', { name: '保存' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('リクエストの形式が正しくありません')
    expect(screen.getByLabelText('英語')).toBeInTheDocument()
  })

  it('edits the entry itself and reloads it', async () => {
    vi.mocked(getEntry).mockResolvedValue(entry)
    vi.mocked(updateEntry).mockResolvedValue(entry)
    const user = userEvent.setup()
    renderAt('/entries/42')

    await user.click(await screen.findByRole('button', { name: 'フレーズを編集' }))
    const japanese = screen.getByLabelText('日本語')
    await user.clear(japanese)
    await user.type(japanese, 'あいつムカつく')
    await user.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() =>
      expect(updateEntry).toHaveBeenCalledWith(42, {
        type: 'phrase',
        japanese_text: 'あいつムカつく',
        note: '友達との会話で使う',
        tag_ids: [],
      }),
    )
    await waitFor(() => expect(getEntry).toHaveBeenCalledTimes(2))
    await waitFor(() => expect(screen.queryByLabelText('日本語')).not.toBeInTheDocument())
  })

  it('closes the entry form on cancel without saving', async () => {
    vi.mocked(getEntry).mockResolvedValue(entry)
    const user = userEvent.setup()
    renderAt('/entries/42')

    await user.click(await screen.findByRole('button', { name: 'フレーズを編集' }))
    await user.click(screen.getByRole('button', { name: 'キャンセル' }))

    expect(screen.queryByLabelText('日本語')).not.toBeInTheDocument()
    expect(
      screen.getByRole('heading', { name: 'あいつマジむかつくんだよねー' }),
    ).toBeInTheDocument()
    expect(updateEntry).not.toHaveBeenCalled()
  })

  it('keeps the entry form open and shows the error when saving fails', async () => {
    vi.mocked(getEntry).mockResolvedValue(entry)
    vi.mocked(updateEntry).mockRejectedValue(
      new ApiError(422, 'VALIDATION_ERROR', 'リクエストの形式が正しくありません'),
    )
    const user = userEvent.setup()
    renderAt('/entries/42')

    await user.click(await screen.findByRole('button', { name: 'フレーズを編集' }))
    await user.click(screen.getByRole('button', { name: '保存' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('リクエストの形式が正しくありません')
    expect(screen.getByLabelText('日本語')).toBeInTheDocument()
  })

  const moreSuggestions: SuggestResponse = {
    japanese_text: 'あいつマジむかつくんだよねー',
    expressions: [
      {
        english_text: "He's so annoying.",
        formality: 'neutral',
        nuance: '既にある表現',
        example_sentence: "He's so annoying.",
        example_translation: 'マジむかつく',
        vocabulary: [],
      },
      {
        english_text: 'He drives me up the wall.',
        formality: 'casual',
        nuance: 'イライラさせられる',
        example_sentence: 'He really drives me up the wall.',
        example_translation: 'あいつにはほんとイライラさせられる',
        vocabulary: [],
      },
    ],
    duplicate_candidates: [],
    model: 'claude-haiku-4-5',
    usage: { input_tokens: 1, output_tokens: 1 },
    scene_tags: [],
    suggested_tag_ids: [],
  }

  it('adds AI-suggested expressions it does not already have', async () => {
    vi.mocked(getEntry).mockResolvedValue(entry)
    vi.mocked(suggestExpressions).mockResolvedValue(moreSuggestions)
    vi.mocked(addExpressions).mockResolvedValue(entry)
    const user = userEvent.setup()
    renderAt('/entries/42')

    await user.click(await screen.findByRole('button', { name: 'AIに別の言い方を提案してもらう' }))

    expect(suggestExpressions).toHaveBeenCalledWith('あいつマジむかつくんだよねー')
    const section = await screen.findByRole('region', { name: 'AIの追加提案' })
    expect(within(section).getByText('He drives me up the wall.')).toBeInTheDocument()
    expect(within(section).queryByText("He's so annoying.")).not.toBeInTheDocument()

    await user.click(within(section).getByRole('button', { name: '提案をすべて追加' }))

    await waitFor(() =>
      expect(addExpressions).toHaveBeenCalledWith(42, [
        {
          english_text: 'He drives me up the wall.',
          formality: 'casual',
          nuance: 'イライラさせられる',
          source: 'ai',
          example_sentences: [
            {
              english_sentence: 'He really drives me up the wall.',
              japanese_translation: 'あいつにはほんとイライラさせられる',
            },
          ],
          vocabulary: [],
        },
      ]),
    )
    await waitFor(() => expect(getEntry).toHaveBeenCalledTimes(2))
    await waitFor(() =>
      expect(screen.queryByRole('region', { name: 'AIの追加提案' })).not.toBeInTheDocument(),
    )
  })

  it('says so when the AI has nothing new to add', async () => {
    vi.mocked(getEntry).mockResolvedValue(entry)
    vi.mocked(suggestExpressions).mockResolvedValue({
      ...moreSuggestions,
      expressions: [moreSuggestions.expressions[0]],
    })
    const user = userEvent.setup()
    renderAt('/entries/42')

    await user.click(await screen.findByRole('button', { name: 'AIに別の言い方を提案してもらう' }))

    expect(await screen.findByText('新しい表現は見つかりませんでした')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: '提案をすべて追加' })).not.toBeInTheDocument()
  })

  it('shows the error when the AI request fails', async () => {
    vi.mocked(getEntry).mockResolvedValue(entry)
    vi.mocked(suggestExpressions).mockRejectedValue(
      new ApiError(502, 'AI_PROVIDER_ERROR', 'AIの呼び出しに失敗しました'),
    )
    const user = userEvent.setup()
    renderAt('/entries/42')

    await user.click(await screen.findByRole('button', { name: 'AIに別の言い方を提案してもらう' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('AIの呼び出しに失敗しました')
  })
})
