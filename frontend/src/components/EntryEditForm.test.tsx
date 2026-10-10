import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { EntryEditForm } from './EntryEditForm'

const entry = {
  type: 'phrase',
  japanese_text: 'あいつマジむかつく',
  note: '友達との会話で使う',
} as const

function setup() {
  const onSave = vi.fn()
  const onCancel = vi.fn()
  render(<EntryEditForm entry={entry} onSave={onSave} onCancel={onCancel} />)
  return { user: userEvent.setup(), onSave, onCancel }
}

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

    expect(onSave).toHaveBeenCalledWith({ type: 'word', japanese_text: 'ムカつく', note: null })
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
