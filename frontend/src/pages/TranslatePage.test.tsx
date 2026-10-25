import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { suggestExpressions } from '../api/ai'
import { ApiError } from '../api/client'
import { addExpressions, createEntry, findDuplicates } from '../api/entries'
import { listTags } from '../api/tags'
import { renderWithQuery } from '../test/render'
import type { SuggestResponse } from '../types/ai'
import type { EntryDetail } from '../types/entry'
import { TranslatePage } from './TranslatePage'

vi.mock('../api/ai')
vi.mock('../api/entries')
vi.mock('../api/tags')

const nerves = {
  surface: 'getting on my nerves',
  headword: "get on someone's nerves",
  kind: 'idiom' as const,
  part_of_speech: 'phrase',
  meaning_ja: 'イライラさせる',
  cefr: 'B2' as const,
}

const suggestion: SuggestResponse = {
  japanese_text: 'あいつマジむかつく',
  expressions: [
    {
      english_text: "He's getting on my nerves.",
      formality: 'casual',
      nuance: '苛立ちが蓄積している感じ',
      example_sentence: 'That guy is really getting on my nerves lately.',
      example_translation: 'あいつ最近マジでむかつくんだよね',
      vocabulary: [nerves],
    },
    {
      english_text: "He's so annoying.",
      formality: 'neutral',
      nuance: '角が立ちにくい言い方',
      example_sentence: "Honestly, he's so annoying.",
      example_translation: '正直、マジでむかつく',
      vocabulary: [],
    },
  ],
  duplicate_candidates: [],
  model: 'claude-haiku-4-5',
  usage: { input_tokens: 1, output_tokens: 1 },
  scene_tags: [],
  suggested_tag_ids: [],
}

const duplicate = { entry_id: 5, japanese_text: '疲れた', similarity: 0.95 }

function setup() {
  renderWithQuery(<TranslatePage />, { route: '/new' })
  return userEvent.setup()
}

async function generate(user: ReturnType<typeof userEvent.setup>, text = 'あいつマジむかつく') {
  await user.type(screen.getByLabelText('翻訳する文'), text)
  await user.click(screen.getByRole('button', { name: '生成' }))
}

async function generateAndSave(user: ReturnType<typeof userEvent.setup>) {
  await generate(user)
  await screen.findByText("He's so annoying.")
  await user.click(screen.getByRole('button', { name: '単語帳に保存' }))
}

beforeEach(() => {
  vi.mocked(suggestExpressions).mockResolvedValue(suggestion)
  vi.mocked(findDuplicates).mockResolvedValue([])
  vi.mocked(listTags).mockResolvedValue([{ id: 3, name: '感情', color: '#2F6E58', entry_count: 1 }])
})

afterEach(() => {
  vi.resetAllMocks()
})

describe('TranslatePage', () => {
  it('is one input box with a generate button, without kind or manual fields', () => {
    setup()

    expect(screen.getByRole('heading', { name: '翻訳' })).toBeInTheDocument()
    expect(screen.getByLabelText('翻訳する文')).toHaveAttribute('placeholder', '日本語か英語を入力')
    expect(screen.queryByRole('radio')).not.toBeInTheDocument()
    expect(screen.queryByLabelText(/自分で書いた英語/)).not.toBeInTheDocument()
    expect(screen.queryByLabelText('フォーマル度')).not.toBeInTheDocument()
  })

  it('asks for text before generating', async () => {
    const user = setup()

    await user.click(screen.getByRole('button', { name: '生成' }))

    expect(await screen.findByText('日本語か英語を入力してください')).toBeInTheDocument()
    expect(suggestExpressions).not.toHaveBeenCalled()
  })

  it('generates English expressions from Japanese', async () => {
    const user = setup()

    await generate(user, ' あいつマジむかつく ')

    expect(suggestExpressions).toHaveBeenCalledWith('あいつマジむかつく')
    expect(await screen.findByText("He's getting on my nerves.")).toBeInTheDocument()
    expect(screen.queryByText('日本語訳')).not.toBeInTheDocument()
  })

  it('shows the Japanese translation when the input is English', async () => {
    vi.mocked(suggestExpressions).mockResolvedValue({ ...suggestion, japanese_text: '疲れ切った' })
    const user = setup()

    await generate(user, "I'm exhausted.")

    const translation = await screen.findByRole('region', { name: '日本語訳' })
    expect(translation).toHaveTextContent('疲れ切った')
  })

  it('saves every expression with the Japanese text and stays on the page', async () => {
    vi.mocked(createEntry).mockResolvedValue({ id: 42 } as EntryDetail)
    vi.mocked(suggestExpressions).mockResolvedValue({ ...suggestion, japanese_text: '疲れ切った' })
    const user = setup()

    await generate(user, "I'm exhausted.")
    await screen.findByText("He's so annoying.")
    await user.click(screen.getByRole('button', { name: '単語帳に保存' }))

    await waitFor(() =>
      expect(createEntry).toHaveBeenCalledWith({
        type: 'phrase',
        japanese_text: '疲れ切った',
        note: null,
        tag_ids: [],
        expressions: [
          expect.objectContaining({
            english_text: "He's getting on my nerves.",
            source: 'ai',
            vocabulary: [nerves],
          }),
          expect.objectContaining({ english_text: "He's so annoying.", vocabulary: [] }),
        ],
      }),
    )
    const saved = await screen.findByRole('status', { name: '保存しました' })
    expect(within(saved).getByRole('link', { name: '保存したフレーズを見る' })).toHaveAttribute(
      'href',
      '/entries/42',
    )
    expect(screen.queryByRole('button', { name: '単語帳に保存' })).not.toBeInTheDocument()
  })

  it('preselects the scene tags the AI chose, which can still be changed', async () => {
    vi.mocked(suggestExpressions).mockResolvedValue({ ...suggestion, suggested_tag_ids: [3] })
    vi.mocked(createEntry).mockResolvedValue({ id: 42 } as EntryDetail)
    const user = setup()

    await generate(user)
    const chip = await screen.findByRole('button', { name: '感情', pressed: true })
    await user.click(chip)
    expect(screen.getByRole('button', { name: '感情', pressed: false })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '感情' }))
    await user.click(screen.getByRole('button', { name: '単語帳に保存' }))

    await waitFor(() =>
      expect(createEntry).toHaveBeenCalledWith(expect.objectContaining({ tag_ids: [3] })),
    )
  })

  it('shows the error when generating fails', async () => {
    vi.mocked(suggestExpressions).mockRejectedValue(
      new ApiError(502, 'AI_PROVIDER_ERROR', 'AIの呼び出しに失敗しました'),
    )
    const user = setup()

    await generate(user)

    expect(await screen.findByRole('alert')).toHaveTextContent('AIの呼び出しに失敗しました')
  })

  it('shows the error when saving fails', async () => {
    vi.mocked(createEntry).mockRejectedValue(
      new ApiError(422, 'VALIDATION_ERROR', 'リクエストの形式が正しくありません'),
    )
    const user = setup()

    await generateAndSave(user)

    expect(await screen.findByRole('alert')).toHaveTextContent('リクエストの形式が正しくありません')
    expect(screen.getByRole('button', { name: '単語帳に保存' })).toBeInTheDocument()
  })

  it('asks before saving when a near-duplicate exists, and can merge into it', async () => {
    vi.mocked(findDuplicates).mockResolvedValue([duplicate])
    vi.mocked(addExpressions).mockResolvedValue({ id: 5 } as EntryDetail)
    const user = setup()

    await generateAndSave(user)

    const dialog = await screen.findByRole('dialog', { name: '似た登録があります' })
    expect(findDuplicates).toHaveBeenCalledWith('あいつマジむかつく')
    await user.click(within(dialog).getByRole('button', { name: '「疲れた」に追加' }))

    await waitFor(() =>
      expect(addExpressions).toHaveBeenCalledWith(5, [
        expect.objectContaining({ english_text: "He's getting on my nerves." }),
        expect.objectContaining({ english_text: "He's so annoying." }),
      ]),
    )
    expect(await screen.findByRole('status', { name: '保存しました' })).toBeInTheDocument()
    expect(createEntry).not.toHaveBeenCalled()
  })

  it('can save separately despite a near-duplicate', async () => {
    vi.mocked(findDuplicates).mockResolvedValue([duplicate])
    vi.mocked(createEntry).mockResolvedValue({ id: 9 } as EntryDetail)
    const user = setup()

    await generateAndSave(user)
    const dialog = await screen.findByRole('dialog', { name: '似た登録があります' })
    await user.click(within(dialog).getByRole('button', { name: '別の登録として保存' }))

    await waitFor(() => expect(createEntry).toHaveBeenCalled())
    expect(addExpressions).not.toHaveBeenCalled()
  })

  it('can cancel the duplicate dialog without saving', async () => {
    vi.mocked(findDuplicates).mockResolvedValue([duplicate])
    const user = setup()

    await generateAndSave(user)
    const dialog = await screen.findByRole('dialog', { name: '似た登録があります' })
    await user.click(within(dialog).getByRole('button', { name: 'キャンセル' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(createEntry).not.toHaveBeenCalled()
  })

  it('points out duplicates returned with the generated result', async () => {
    vi.mocked(suggestExpressions).mockResolvedValue({
      ...suggestion,
      duplicate_candidates: [duplicate],
    })
    const user = setup()

    await generate(user)

    const notice = await screen.findByRole('status')
    expect(notice).toHaveTextContent('すでに似た登録があります')
    expect(within(notice).getByRole('link', { name: '疲れた' })).toHaveAttribute(
      'href',
      '/entries/5',
    )
  })
})
