import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import { createEntry, deleteEntry, listEntries } from '../api/entries'
import { renderWithQuery } from '../test/render'
import type { EntryList } from '../types/entry'
import { EntriesPage } from './EntriesPage'

vi.mock('../api/entries')

const page = (items: EntryList['items']): EntryList => ({
  items,
  total: items.length,
  page: 1,
  page_size: 20,
})

beforeEach(() => {
  vi.mocked(listEntries).mockResolvedValue(
    page([{ id: 1, type: 'word', japanese_text: '疲れた', expression_count: 1 }]),
  )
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

  it('searches by keyword', async () => {
    const user = userEvent.setup()
    renderWithQuery(<EntriesPage />)
    await screen.findByText('疲れた')

    await user.type(screen.getByRole('searchbox', { name: '検索' }), 'むかつ')

    await waitFor(() =>
      expect(listEntries).toHaveBeenLastCalledWith(expect.objectContaining({ query: 'むかつ' })),
    )
  })

  it('creates an entry and refreshes the list', async () => {
    vi.mocked(createEntry).mockResolvedValue({} as never)
    const user = userEvent.setup()
    renderWithQuery(<EntriesPage />)
    await screen.findByText('疲れた')
    vi.mocked(listEntries).mockResolvedValue(
      page([{ id: 2, type: 'phrase', japanese_text: 'むかつく', expression_count: 0 }]),
    )

    await user.type(screen.getByLabelText('日本語'), 'むかつく')
    await user.click(screen.getByRole('button', { name: '登録する' }))

    expect(createEntry).toHaveBeenCalledWith(expect.objectContaining({ japanese_text: 'むかつく' }))
    expect(await screen.findByRole('button', { name: '「むかつく」を削除' })).toBeInTheDocument()
  })

  it('shows the API error and keeps the input when creating fails', async () => {
    vi.mocked(createEntry).mockRejectedValue(
      new ApiError(422, 'VALIDATION_ERROR', 'リクエストの形式が正しくありません'),
    )
    const user = userEvent.setup()
    renderWithQuery(<EntriesPage />)
    await screen.findByText('疲れた')

    await user.type(screen.getByLabelText('日本語'), 'むかつく')
    await user.click(screen.getByRole('button', { name: '登録する' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('リクエストの形式が正しくありません')
    expect(screen.getByLabelText('日本語')).toHaveValue('むかつく')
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
