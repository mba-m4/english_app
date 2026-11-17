import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { listTags } from '../api/tags'
import { renderWithQuery } from '../test/render'
import type { EntryDetail } from '../types/entry'
import { EntryEditForm } from './EntryEditForm'

vi.mock('../api/tags')

const feeling = { id: 3, name: '感情', color: '#2F6E58' }
const slang = { id: 7, name: '口語', color: '#2F6E58' }
const entry: Pick<EntryDetail, 'type' | 'japanese_text' | 'note' | 'tags'> = {
  type: 'phrase',
  japanese_text: 'あいつマジむかつく',
  note: '友達との会話で使う',
  tags: [feeling],
}

function setup() {
  const onSave = vi.fn()
  const onCancel = vi.fn()
  renderWithQuery(<EntryEditForm entry={entry} onSave={onSave} onCancel={onCancel} />)
  return { user: userEvent.setup(), onSave, onCancel }
}

beforeEach(() => {
  vi.mocked(listTags).mockResolvedValue(
    [feeling, slang].map((t) => ({ ...t, entry_count: 0, vocab_count: 0 })),
  )
})

afterEach(() => {
  vi.resetAllMocks()
})

describe('EntryEditForm', () => {
  it('starts with the current values', () => {
    setup()

    expect(screen.getByLabelText('フレーズ')).toBeChecked()
    expect(screen.getByLabelText('日本語')).toHaveValue('あいつマジむかつく')
    expect(screen.getByLabelText('メモ')).toHaveValue('友達との会話で使う')
  })

  it('saves trimmed values and turns an empty note into null', async () => {
    const { user, onSave } = setup()

    await user.click(screen.getByLabelText('単語'))
    await user.clear(screen.getByLabelText('日本語'))
    await user.type(screen.getByLabelText('日本語'), ' ムカつく ')
    await user.clear(screen.getByLabelText('メモ'))
    await user.click(screen.getByRole('button', { name: '保存' }))

    expect(onSave).toHaveBeenCalledWith({
      type: 'word',
      japanese_text: 'ムカつく',
      note: null,
      tag_ids: [3],
    })
  })

  it('saves the changed tag selection', async () => {
    const { user, onSave } = setup()

    await user.click(await screen.findByRole('button', { name: '感情' }))
    await user.click(screen.getByRole('button', { name: '口語' }))
    await user.click(screen.getByRole('button', { name: '保存' }))

    expect(onSave).toHaveBeenCalledWith(expect.objectContaining({ tag_ids: [7] }))
  })

  it('requires the Japanese text', async () => {
    const { user, onSave } = setup()

    await user.clear(screen.getByLabelText('日本語'))
    await user.click(screen.getByRole('button', { name: '保存' }))

    expect(await screen.findByText('日本語を入力してください')).toBeInTheDocument()
    expect(onSave).not.toHaveBeenCalled()
  })

  it('can be cancelled', async () => {
    const { user, onCancel, onSave } = setup()

    await user.click(screen.getByRole('button', { name: 'キャンセル' }))

    expect(onCancel).toHaveBeenCalled()
    expect(onSave).not.toHaveBeenCalled()
  })
})
