import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createTag, listTags } from '../api/tags'
import { renderWithQuery } from '../test/render'
import { TagPicker } from './TagPicker'

vi.mock('../api/tags')

const tags = [
  { id: 3, name: '感情', color: '#2F6E58' },
  { id: 7, name: '口語', color: '#2F6E58' },
]

function setup(value: number[] = []) {
  const onChange = vi.fn()
  renderWithQuery(<TagPicker value={value} onChange={onChange} />)
  return { user: userEvent.setup(), onChange }
}

beforeEach(() => {
  vi.mocked(listTags).mockResolvedValue(tags.map((t) => ({ ...t, entry_count: 0, vocab_count: 0 })))
})

afterEach(() => {
  vi.resetAllMocks()
})

describe('TagPicker', () => {
  it('shows every tag as a toggle reflecting the selection', async () => {
    setup([7])

    expect(await screen.findByRole('button', { name: '感情' })).toHaveAttribute(
      'aria-pressed',
      'false',
    )
    expect(screen.getByRole('button', { name: '口語' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('toggles tags on and off', async () => {
    const { user, onChange } = setup([7])

    await user.click(await screen.findByRole('button', { name: '感情' }))
    expect(onChange).toHaveBeenLastCalledWith([7, 3])

    await user.click(screen.getByRole('button', { name: '口語' }))
    expect(onChange).toHaveBeenLastCalledWith([])
  })

  it('creates a new tag and selects it', async () => {
    vi.mocked(createTag).mockResolvedValue({ id: 9, name: '職場', color: '#2F6E58' })
    const { user, onChange } = setup([3])

    await user.type(await screen.findByLabelText('新しいタグ'), ' 職場 ')
    await user.click(screen.getByRole('button', { name: 'タグを追加' }))

    await waitFor(() => expect(createTag).toHaveBeenCalledWith('職場'))
    await waitFor(() => expect(onChange).toHaveBeenLastCalledWith([3, 9]))
    expect(screen.getByLabelText('新しいタグ')).toHaveValue('')
  })

  it('selects an existing tag instead of creating a duplicate', async () => {
    const { user, onChange } = setup()

    await user.type(await screen.findByLabelText('新しいタグ'), '口語')
    await user.click(screen.getByRole('button', { name: 'タグを追加' }))

    expect(createTag).not.toHaveBeenCalled()
    expect(onChange).toHaveBeenLastCalledWith([7])
  })
})
