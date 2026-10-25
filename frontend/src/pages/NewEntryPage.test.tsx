import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { suggestExpressions } from '../api/ai'
import { ApiError } from '../api/client'
import { addExpressions, createEntry, findDuplicates } from '../api/entries'
import { listTags } from '../api/tags'
import { renderWithQuery } from '../test/render'
import type { SuggestResponse } from '../types/ai'
import type { EntryDetail } from '../types/entry'
import { NewEntryPage } from './NewEntryPage'

vi.mock('../api/ai')
vi.mock('../api/entries')
vi.mock('../api/tags')

const suggestion: SuggestResponse = {
  expressions: [
    {
      english_text: "He's getting on my nerves.",
      formality: 'casual',
      nuance: '苛立ちが蓄積している感じ',
      example_sentence: 'That guy is really getting on my nerves lately.',
      example_translation: 'あいつ最近マジでむかつくんだよね',
      vocabulary: [
        {
          surface: 'getting on my nerves',
          headword: "get on someone's nerves",
          kind: 'idiom',
          part_of_speech: 'phrase',
          meaning_ja: 'イライラさせる',
          cefr: 'B2',
        },
      ],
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

beforeEach(() => {
  vi.mocked(findDuplicates).mockResolvedValue([])
  vi.mocked(listTags).mockResolvedValue([{ id: 3, name: '感情', color: '#2F6E58', entry_count: 1 }])
})

afterEach(() => {
  vi.resetAllMocks()
})

const duplicate = { entry_id: 5, japanese_text: '疲れた', similarity: 0.95 }

async function submitManual(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText('日本語'), '疲れたー')
  await user.type(screen.getByLabelText('自分で書いた英語（任意）'), "I'm beat.")
  await user.click(screen.getByRole('button', { name: '登録する' }))
}

describe('NewEntryPage', () => {
  it('requires japanese text before asking the AI', async () => {
    const user = setup()

    await user.click(screen.getByRole('button', { name: 'AIに提案してもらう' }))

    expect(await screen.findByText('日本語を入力してください')).toBeInTheDocument()
    expect(suggestExpressions).not.toHaveBeenCalled()
  })

  it('shows AI suggestions as a plain list without checkboxes', async () => {
    vi.mocked(suggestExpressions).mockResolvedValue(suggestion)
    const user = setup()

    await user.type(screen.getByLabelText('日本語'), ' あいつマジむかつく ')
    await user.click(screen.getByRole('button', { name: 'AIに提案してもらう' }))

    expect(suggestExpressions).toHaveBeenCalledWith('あいつマジむかつく')
    expect(await screen.findByText("He's getting on my nerves.")).toBeInTheDocument()
    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument()
  })

  it('saves every AI suggestion and opens the detail page', async () => {
    vi.mocked(suggestExpressions).mockResolvedValue(suggestion)
    vi.mocked(createEntry).mockResolvedValue({ id: 42 } as EntryDetail)
    const user = setup()

    await user.type(screen.getByLabelText('日本語'), 'あいつマジむかつく')
    await user.click(screen.getByRole('button', { name: 'AIに提案してもらう' }))
    await screen.findByText("He's so annoying.")
    await user.click(screen.getByRole('button', { name: '登録する' }))

    await waitFor(() =>
      expect(createEntry).toHaveBeenCalledWith({
        type: 'phrase',
        japanese_text: 'あいつマジむかつく',
        note: null,
        tag_ids: [],
        expressions: [
          {
            english_text: "He's getting on my nerves.",
            formality: 'casual',
            nuance: '苛立ちが蓄積している感じ',
            source: 'ai',
            example_sentences: [
              {
                english_sentence: 'That guy is really getting on my nerves lately.',
                japanese_translation: 'あいつ最近マジでむかつくんだよね',
              },
            ],
            vocabulary: suggestion.expressions[0].vocabulary,
          },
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
            vocabulary: [],
          },
        ],
      }),
    )
    expect(await screen.findByText('detail page')).toBeInTheDocument()
  })

  it('preselects the scene tags the AI chose, which can still be changed', async () => {
    vi.mocked(suggestExpressions).mockResolvedValue({ ...suggestion, suggested_tag_ids: [3] })
    vi.mocked(createEntry).mockResolvedValue({ id: 42 } as EntryDetail)
    const user = setup()

    await user.type(screen.getByLabelText('日本語'), 'あいつマジむかつく')
    await user.click(screen.getByRole('button', { name: 'AIに提案してもらう' }))
    const chip = await screen.findByRole('button', { name: '感情', pressed: true })

    await user.click(chip)
    expect(screen.getByRole('button', { name: '感情', pressed: false })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '感情' }))
    await user.click(screen.getByRole('button', { name: '登録する' }))

    await waitFor(() =>
      expect(createEntry).toHaveBeenCalledWith(expect.objectContaining({ tag_ids: [3] })),
    )
  })

  it('saves the selected tags with the entry', async () => {
    vi.mocked(createEntry).mockResolvedValue({ id: 1 } as EntryDetail)
    const user = setup()

    await user.click(await screen.findByRole('button', { name: '感情' }))
    await submitManual(user)

    await waitFor(() =>
      expect(createEntry).toHaveBeenCalledWith(expect.objectContaining({ tag_ids: [3] })),
    )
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

  it('requires AI suggestions or a manual expression before saving', async () => {
    const user = setup()

    await user.type(screen.getByLabelText('日本語'), '疲れた')
    await user.click(screen.getByRole('button', { name: '登録する' }))

    expect(
      await screen.findByText('AIに提案してもらうか、英語を入力してください'),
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

  it('asks before saving when a near-duplicate exists, and can merge into it', async () => {
    vi.mocked(findDuplicates).mockResolvedValue([duplicate])
    vi.mocked(addExpressions).mockResolvedValue({ id: 5 } as EntryDetail)
    const user = setup()

    await submitManual(user)

    const dialog = await screen.findByRole('dialog', { name: '似た登録があります' })
    expect(findDuplicates).toHaveBeenCalledWith('疲れたー')
    expect(createEntry).not.toHaveBeenCalled()

    await user.click(within(dialog).getByRole('button', { name: '「疲れた」に追加' }))

    await waitFor(() =>
      expect(addExpressions).toHaveBeenCalledWith(5, [
        { english_text: "I'm beat.", formality: 'casual', source: 'manual' },
      ]),
    )
    expect(await screen.findByText('detail page')).toBeInTheDocument()
  })

  it('can register separately despite a near-duplicate', async () => {
    vi.mocked(findDuplicates).mockResolvedValue([duplicate])
    vi.mocked(createEntry).mockResolvedValue({ id: 9 } as EntryDetail)
    const user = setup()

    await submitManual(user)
    const dialog = await screen.findByRole('dialog', { name: '似た登録があります' })
    await user.click(within(dialog).getByRole('button', { name: '別の登録として保存' }))

    await waitFor(() =>
      expect(createEntry).toHaveBeenCalledWith(
        expect.objectContaining({ japanese_text: '疲れたー' }),
      ),
    )
    expect(addExpressions).not.toHaveBeenCalled()
  })

  it('only offers merging when the exact same phrase already exists', async () => {
    vi.mocked(findDuplicates).mockResolvedValue([
      { ...duplicate, japanese_text: '疲れた ー', similarity: 1 },
    ])
    const user = setup()

    await submitManual(user)

    const dialog = await screen.findByRole('dialog', { name: '同じフレーズが登録済みです' })
    expect(within(dialog).getByRole('button', { name: '「疲れた ー」に追加' })).toBeInTheDocument()
    expect(
      within(dialog).queryByRole('button', { name: '別の登録として保存' }),
    ).not.toBeInTheDocument()
  })

  it('can cancel the duplicate dialog without saving', async () => {
    vi.mocked(findDuplicates).mockResolvedValue([duplicate])
    const user = setup()

    await submitManual(user)
    const dialog = await screen.findByRole('dialog', { name: '似た登録があります' })
    await user.click(within(dialog).getByRole('button', { name: 'キャンセル' }))

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(createEntry).not.toHaveBeenCalled()
    expect(addExpressions).not.toHaveBeenCalled()
  })

  it('points out duplicates returned with the AI suggestion', async () => {
    vi.mocked(suggestExpressions).mockResolvedValue({
      ...suggestion,
      duplicate_candidates: [duplicate],
    })
    const user = setup()

    await user.type(screen.getByLabelText('日本語'), '疲れたー')
    await user.click(screen.getByRole('button', { name: 'AIに提案してもらう' }))

    const notice = await screen.findByRole('status')
    expect(notice).toHaveTextContent('すでに似た登録があります')
    expect(within(notice).getByRole('link', { name: '疲れた' })).toHaveAttribute(
      'href',
      '/entries/5',
    )
  })
})
