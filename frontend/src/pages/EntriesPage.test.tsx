import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import { deleteEntry, listEntries } from '../api/entries'
import { listTags } from '../api/tags'
import { renderWithQuery } from '../test/render'
import type { EntryList } from '../types/entry'
import { EntriesPage } from './EntriesPage'

vi.mock('../api/entries')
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
        tags: [],
        created_at: '2026-10-11T15:30:00Z',
      },
    ]),
  )
  vi.mocked(listTags).mockResolvedValue([{ id: 3, name: '感情', color: '#2F6E58', entry_count: 1 }])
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
      expect.objectContaining({ sort: 'newest', added: undefined, type: undefined }),
    )
  })

  it('sorts and filters by added date and type', async () => {
    const user = userEvent.setup()
    renderWithQuery(<EntriesPage />)
    await screen.findByText('疲れた')

    await user.selectOptions(screen.getByLabelText('並び順'), '古い順')
    await user.selectOptions(screen.getByLabelText('追加日'), '今日')
    await user.selectOptions(screen.getByLabelText('種類'), '単語')

    await waitFor(() =>
      expect(listEntries).toHaveBeenLastCalledWith(
        expect.objectContaining({ sort: 'oldest', added: 'today', type: 'word' }),
      ),
    )

    await user.selectOptions(screen.getByLabelText('追加日'), '7日以内')
    await waitFor(() =>
      expect(listEntries).toHaveBeenLastCalledWith(expect.objectContaining({ added: 'week' })),
    )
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
    renderWithQuery(<EntriesPage />, { route: '/?tag_id=3' })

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
