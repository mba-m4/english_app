import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import { deleteEntry, listEntries } from '../api/entries'
import { getStudyOverview } from '../api/study'
import { addTagToEntries, listTags, removeTagFromEntries } from '../api/tags'
import { renderWithQuery } from '../test/render'
import type { EntryList } from '../types/entry'
import { EntriesPage } from './EntriesPage'

vi.mock('../api/entries')
vi.mock('../api/study')
vi.mock('../api/tags')

const page = (items: EntryList['items']): EntryList => ({
  items,
  total: items.length,
  page: 1,
  page_size: 20,
})

beforeEach(() => {
  vi.mocked(listEntries).mockResolvedValue(
    page([
      {
        id: 1,
        type: 'word',
        japanese_text: '疲れた',
        expression_count: 1,
        first_expression: 'x',
        tags: [],
        created_at: '2026-10-11T15:30:00Z',
      },
    ]),
  )
  vi.mocked(listTags).mockResolvedValue([
    { id: 3, name: '感情', color: '#2F6E58', entry_count: 1, vocab_count: 0 },
  ])
})

afterEach(() => {
  vi.resetAllMocks()
  vi.unstubAllGlobals()
})

describe('EntriesPage', () => {
  it('shows entries from the API with the total count', async () => {
    renderWithQuery(<EntriesPage />)

    expect(await screen.findByText('疲れた')).toBeInTheDocument()
    expect(screen.getByText('1件')).toBeInTheDocument()
  })

  it('filters by tag', async () => {
    const user = userEvent.setup()
    renderWithQuery(<EntriesPage />)
    await screen.findByText('疲れた')

    await user.selectOptions(await screen.findByLabelText('タグで絞り込み'), '感情')

    await waitFor(() =>
      expect(listEntries).toHaveBeenLastCalledWith(expect.objectContaining({ tagId: 3 })),
    )

    await user.selectOptions(screen.getByLabelText('タグで絞り込み'), 'すべてのタグ')

    await waitFor(() =>
      expect(listEntries).toHaveBeenLastCalledWith(expect.objectContaining({ tagId: undefined })),
    )
  })

  it('lists newest first with no date or type filter by default', async () => {
    renderWithQuery(<EntriesPage />)
    await screen.findByText('疲れた')

    expect(listEntries).toHaveBeenLastCalledWith(
      expect.objectContaining({ sort: 'newest', added: undefined }),
    )
    expect(vi.mocked(listEntries).mock.lastCall?.[0]?.type).toBeUndefined()
  })

  it('sorts and filters by added date', async () => {
    const user = userEvent.setup()
    renderWithQuery(<EntriesPage />)
    await screen.findByText('疲れた')

    await user.selectOptions(screen.getByLabelText('並び順'), '古い順')
    await user.selectOptions(screen.getByLabelText('追加日'), '今日')

    await waitFor(() =>
      expect(listEntries).toHaveBeenLastCalledWith(
        expect.objectContaining({ sort: 'oldest', added: 'today' }),
      ),
    )

    await user.selectOptions(screen.getByLabelText('追加日'), '7日以内')
    await waitFor(() =>
      expect(listEntries).toHaveBeenLastCalledWith(expect.objectContaining({ added: 'week' })),
    )
  })

  it('opens with the added date given in the URL', async () => {
    renderWithQuery(<EntriesPage />, { route: '/entries?added=today' })

    expect(await screen.findByLabelText('追加日')).toHaveDisplayValue('今日')
    expect(listEntries).toHaveBeenLastCalledWith(expect.objectContaining({ added: 'today' }))
  })

  it('has no word/phrase tabs; phrases are just the translation history', async () => {
    renderWithQuery(<EntriesPage />, { route: '/entries?type=word' })

    expect(screen.getByRole('heading', { name: '翻訳したフレーズ' })).toBeInTheDocument()
    expect(screen.queryByRole('navigation', { name: '種類' })).not.toBeInTheDocument()
    await waitFor(() => expect(listEntries).toHaveBeenCalled())
    expect(vi.mocked(listEntries).mock.lastCall?.[0]?.type).toBeUndefined()
  })

  it('says nothing matches instead of nothing registered when filtered', async () => {
    const user = userEvent.setup()
    renderWithQuery(<EntriesPage />)
    await screen.findByText('疲れた')
    vi.mocked(listEntries).mockResolvedValue(page([]))

    await user.selectOptions(screen.getByLabelText('追加日'), '今日')

    expect(await screen.findByText('条件に合う登録がありません。')).toBeInTheDocument()
    expect(screen.queryByText(/まだ登録がありません/)).not.toBeInTheDocument()
  })

  it('starts filtered by the tag given in the URL', async () => {
    renderWithQuery(<EntriesPage />, { route: '/entries?tag_id=3' })

    await waitFor(() =>
      expect(listEntries).toHaveBeenLastCalledWith(expect.objectContaining({ tagId: 3 })),
    )
    expect(await screen.findByLabelText('タグで絞り込み')).toHaveDisplayValue('感情')
  })

  it('searches by keyword', async () => {
    const user = userEvent.setup()
    renderWithQuery(<EntriesPage />)
    await screen.findByText('疲れた')

    await user.type(screen.getByRole('searchbox', { name: '検索' }), 'むかつ')

    await waitFor(() =>
      expect(listEntries).toHaveBeenLastCalledWith(expect.objectContaining({ query: 'むかつ' })),
    )
  })

  it('deletes an entry after confirmation', async () => {
    vi.stubGlobal(
      'confirm',
      vi.fn(() => true),
    )
    vi.mocked(deleteEntry).mockResolvedValue()
    const user = userEvent.setup()
    renderWithQuery(<EntriesPage />)

    await user.click(await screen.findByRole('button', { name: '「疲れた」を削除' }))

    await waitFor(() => expect(deleteEntry).toHaveBeenCalledWith(1))
  })

  it('does not delete when confirmation is cancelled', async () => {
    vi.stubGlobal(
      'confirm',
      vi.fn(() => false),
    )
    const user = userEvent.setup()
    renderWithQuery(<EntriesPage />)

    await user.click(await screen.findByRole('button', { name: '「疲れた」を削除' }))

    expect(deleteEntry).not.toHaveBeenCalled()
  })

  it('shows an error when the list fails to load', async () => {
    vi.mocked(listEntries).mockRejectedValue(new ApiError(500, 'INTERNAL_ERROR', '内部エラー'))
    renderWithQuery(<EntriesPage />)

    expect(await screen.findByRole('alert')).toHaveTextContent('一覧を取得できませんでした')
  })
})

describe('EntriesPage review reminder', () => {
  const overview = {
    total: 10,
    due_count: 3,
    status_counts: { new: 4, forgotten: 3, learning: 3, remembered: 0 },
    reviews_today: 0,
    daily_goal: 20,
    time_limit_seconds: null,
    session_size: 20,
    auto_explanation: 'missed' as const,
  }

  it('reminds about reviews due today with a link to study', async () => {
    vi.mocked(getStudyOverview).mockResolvedValue(overview)
    renderWithQuery(<EntriesPage />)

    const reminder = await screen.findByRole('status', { name: '復習のお知らせ' })
    expect(reminder).toHaveTextContent('今日の復習3件')
    expect(within(reminder).getByRole('link', { name: '復習する' })).toHaveAttribute(
      'href',
      '/study',
    )
  })

  it('stays quiet when nothing is due', async () => {
    vi.mocked(getStudyOverview).mockResolvedValue({ ...overview, due_count: 0 })
    renderWithQuery(<EntriesPage />)

    await screen.findByText('疲れた')
    expect(screen.queryByRole('status', { name: '復習のお知らせ' })).not.toBeInTheDocument()
  })
})

describe('EntriesPage bulk tagging', () => {
  const twoEntries = page([
    {
      id: 1,
      type: 'word',
      japanese_text: '疲れた',
      expression_count: 1,
      first_expression: 'x',
      tags: [],
      created_at: '2026-10-11T15:30:00Z',
    },
    {
      id: 2,
      type: 'phrase',
      japanese_text: '会議だるい',
      expression_count: 1,
      first_expression: 'x',
      tags: [],
      created_at: '2026-10-11T15:30:00Z',
    },
  ])

  beforeEach(() => {
    vi.mocked(listEntries).mockResolvedValue(twoEntries)
  })

  async function startSelecting() {
    const user = userEvent.setup()
    renderWithQuery(<EntriesPage />)
    await screen.findByText('疲れた')
    await user.click(screen.getByRole('button', { name: 'まとめてタグ付け' }))
    return user
  }

  it('has no checkboxes until bulk tagging starts', async () => {
    renderWithQuery(<EntriesPage />)
    await screen.findByText('疲れた')

    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument()
  })

  it('adds the chosen tag to the selected entries', async () => {
    vi.mocked(addTagToEntries).mockResolvedValue({
      id: 3,
      name: '感情',
      color: '#2F6E58',
      entry_count: 2,
      vocab_count: 0,
    })
    const user = await startSelecting()

    expect(screen.getByText('0件選択中')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'タグを付ける' })).toBeDisabled()

    await user.click(screen.getByRole('checkbox', { name: '「疲れた」を選択' }))
    await user.click(screen.getByRole('checkbox', { name: '「会議だるい」を選択' }))
    await user.selectOptions(screen.getByLabelText('付け外しするタグ'), '感情')
    await user.click(screen.getByRole('button', { name: 'タグを付ける' }))

    await waitFor(() => expect(addTagToEntries).toHaveBeenCalledWith(3, [1, 2]))
    expect(await screen.findByRole('status')).toHaveTextContent('2件に「感情」を付けました')
    expect(screen.getByText('0件選択中')).toBeInTheDocument()
  })

  it('removes the chosen tag from the selected entries', async () => {
    vi.mocked(removeTagFromEntries).mockResolvedValue({
      id: 3,
      name: '感情',
      color: '#2F6E58',
      entry_count: 0,
      vocab_count: 0,
    })
    const user = await startSelecting()

    await user.click(screen.getByRole('checkbox', { name: '「会議だるい」を選択' }))
    await user.selectOptions(screen.getByLabelText('付け外しするタグ'), '感情')
    await user.click(screen.getByRole('button', { name: 'タグを外す' }))

    await waitFor(() => expect(removeTagFromEntries).toHaveBeenCalledWith(3, [2]))
    expect(await screen.findByRole('status')).toHaveTextContent('1件から「感情」を外しました')
  })

  it('selects every listed entry and deselects them again', async () => {
    const user = await startSelecting()

    await user.click(screen.getByRole('button', { name: '表示中をすべて選択' }))
    expect(screen.getByText('2件選択中')).toBeInTheDocument()

    await user.click(screen.getByRole('checkbox', { name: '「疲れた」を選択' }))
    expect(screen.getByText('1件選択中')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: '選択をやめる' }))
    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'まとめてタグ付け' })).toBeInTheDocument()
  })

  it('shows an error when bulk tagging fails', async () => {
    vi.mocked(addTagToEntries).mockRejectedValue(
      new ApiError(404, 'ENTRY_NOT_FOUND', '指定されたentryが見つかりません'),
    )
    const user = await startSelecting()

    await user.click(screen.getByRole('checkbox', { name: '「疲れた」を選択' }))
    await user.selectOptions(screen.getByLabelText('付け外しするタグ'), '感情')
    await user.click(screen.getByRole('button', { name: 'タグを付ける' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('指定されたentryが見つかりません')
  })
})
