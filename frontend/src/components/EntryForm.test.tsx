import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { EntryForm } from './EntryForm'

function setup() {
  const onSubmit = vi.fn().mockResolvedValue(undefined)
  render(<EntryForm onSubmit={onSubmit} />)
  return { onSubmit, user: userEvent.setup() }
}

describe('EntryForm', () => {
  it('requires japanese text', async () => {
    const { onSubmit, user } = setup()

    await user.type(screen.getByLabelText('日本語'), '   ')
    await user.click(screen.getByRole('button', { name: '登録する' }))

    expect(await screen.findByText('日本語を入力してください')).toBeInTheDocument()
    expect(onSubmit).not.toHaveBeenCalled()
  })

  it('submits japanese-only entry without expressions', async () => {
    const { onSubmit, user } = setup()

    await user.type(screen.getByLabelText('日本語'), ' むかつく ')
    await user.click(screen.getByRole('radio', { name: '単語' }))
    await user.click(screen.getByRole('button', { name: '登録する' }))

    await waitFor(() =>
      expect(onSubmit).toHaveBeenCalledWith({
        type: 'word',
        japanese_text: 'むかつく',
        note: null,
        expressions: [],
      }),
    )
  })

  it('includes a manual expression when english text is given', async () => {
    const { onSubmit, user } = setup()

    await user.type(screen.getByLabelText('日本語'), 'あいつマジむかつく')
    await user.type(screen.getByLabelText('メモ'), '友達との会話')
    await user.type(screen.getByLabelText('英語表現（任意）'), "He's getting on my nerves.")
    await user.selectOptions(screen.getByLabelText('フォーマル度'), 'slang')
    await user.click(screen.getByRole('button', { name: '登録する' }))

    await waitFor(() =>
      expect(onSubmit).toHaveBeenCalledWith({
        type: 'phrase',
        japanese_text: 'あいつマジむかつく',
        note: '友達との会話',
        expressions: [
          { english_text: "He's getting on my nerves.", formality: 'slang', source: 'manual' },
        ],
      }),
    )
  })

  it('clears the form after a successful submit', async () => {
    const { user } = setup()

    await user.type(screen.getByLabelText('日本語'), 'むかつく')
    await user.click(screen.getByRole('button', { name: '登録する' }))

    await waitFor(() => expect(screen.getByLabelText('日本語')).toHaveValue(''))
  })

  it('keeps the input when submit fails', async () => {
    const onSubmit = vi.fn().mockRejectedValue(new Error('boom'))
    const user = userEvent.setup()
    render(<EntryForm onSubmit={onSubmit} />)

    await user.type(screen.getByLabelText('日本語'), 'むかつく')
    await user.click(screen.getByRole('button', { name: '登録する' }))

    await waitFor(() => expect(onSubmit).toHaveBeenCalled())
    expect(screen.getByLabelText('日本語')).toHaveValue('むかつく')
  })
})
