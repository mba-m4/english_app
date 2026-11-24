import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import { createTag, deleteTag, listTags, updateTag } from '../api/tags'
import { renderWithQuery } from '../test/render'
import { TagsPage } from './TagsPage'

vi.mock('../api/tags')

beforeEach(() => {
  vi.mocked(listTags).mockResolvedValue([
    { id: 3, name: '仕事', color: '#2F6E58', entry_count: 2, vocab_count: 5 },
    { id: 4, name: '感情', color: '#2F6E58', entry_count: 0, vocab_count: 0 },
  ])
})

afterEach(() => {
  vi.resetAllMocks()
  vi.unstubAllGlobals()
})

function row(name: string) {
  return screen.getAllByRole('listitem').find((li) => within(li).queryByText(name))!
}

describe('TagsPage', () => {
  it('links back to the settings', () => {
    renderWithQuery(<TagsPage />)

    expect(screen.getByRole('link', { name: /設定/ })).toHaveAttribute('href', '/settings')
  })

  it('lists tags with word counts linking to the filtered word list', async () => {
    renderWithQuery(<TagsPage />)

    const link = await screen.findByRole('link', { name: '仕事 5語' })
    expect(link).toHaveAttribute('href', '/vocab?tag_id=3')
    expect(screen.getByRole('link', { name: '感情 0語' })).toHaveAttribute(
      'href',
      '/vocab?tag_id=4',
    )
  })

  it('creates a tag', async () => {
    vi.mocked(createTag).mockResolvedValue({ id: 5, name: '旅行', color: '#2F6E58' })
    const user = userEvent.setup()
    renderWithQuery(<TagsPage />)
    await screen.findByText('仕事')

    await user.type(screen.getByLabelText('新しいタグ'), '旅行')
    await user.click(screen.getByRole('button', { name: '追加' }))

    await waitFor(() => expect(createTag).toHaveBeenCalledWith('旅行'))
    await waitFor(() => expect(listTags).toHaveBeenCalledTimes(2))
    expect(screen.getByLabelText('新しいタグ')).toHaveValue('')
  })

  it('renames a tag', async () => {
    vi.mocked(updateTag).mockResolvedValue({ id: 3, name: '職場', color: '#2F6E58' })
    const user = userEvent.setup()
    renderWithQuery(<TagsPage />)
    await screen.findByText('仕事')

    await user.click(within(row('仕事')).getByRole('button', { name: '名前を変更' }))
    const input = screen.getByLabelText('「仕事」の新しい名前')
    await user.clear(input)
    await user.type(input, '職場')
    await user.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() => expect(updateTag).toHaveBeenCalledWith(3, { name: '職場' }))
    await waitFor(() =>
      expect(screen.queryByLabelText('「仕事」の新しい名前')).not.toBeInTheDocument(),
    )
  })

  it('shows the error when the new name is taken', async () => {
    vi.mocked(updateTag).mockRejectedValue(
      new ApiError(409, 'TAG_ALREADY_EXISTS', 'タグ「感情」はすでにあります'),
    )
    const user = userEvent.setup()
    renderWithQuery(<TagsPage />)
    await screen.findByText('仕事')

    await user.click(within(row('仕事')).getByRole('button', { name: '名前を変更' }))
    const input = screen.getByLabelText('「仕事」の新しい名前')
    await user.clear(input)
    await user.type(input, '感情')
    await user.click(screen.getByRole('button', { name: '保存' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('タグ「感情」はすでにあります')
    expect(screen.getByLabelText('「仕事」の新しい名前')).toBeInTheDocument()
  })

  it('deletes a tag after confirming, mentioning that entries are kept', async () => {
    const confirm = vi.fn(() => true)
    vi.stubGlobal('confirm', confirm)
    vi.mocked(deleteTag).mockResolvedValue(undefined)
    const user = userEvent.setup()
    renderWithQuery(<TagsPage />)
    await screen.findByText('仕事')

    await user.click(within(row('仕事')).getByRole('button', { name: '削除' }))

    expect(confirm).toHaveBeenCalledWith(expect.stringContaining('単語やフレーズは削除されません'))
    await waitFor(() => expect(deleteTag).toHaveBeenCalledWith(3))
  })

  it('does not delete when cancelled', async () => {
    vi.stubGlobal(
      'confirm',
      vi.fn(() => false),
    )
    const user = userEvent.setup()
    renderWithQuery(<TagsPage />)
    await screen.findByText('仕事')

    await user.click(within(row('仕事')).getByRole('button', { name: '削除' }))

    expect(deleteTag).not.toHaveBeenCalled()
  })

  it('shows an empty state without tags', async () => {
    vi.mocked(listTags).mockResolvedValue([])

    renderWithQuery(<TagsPage />)

    expect(await screen.findByText(/まだタグがありません/)).toBeInTheDocument()
  })
})
