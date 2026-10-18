import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { ExampleSentenceForm } from './ExampleSentenceForm'

function setup(initial?: { english_sentence: string; japanese_translation: string }) {
  const onSave = vi.fn()
  const onCancel = vi.fn()
  render(
    <ExampleSentenceForm idPrefix="ex" initial={initial} onSave={onSave} onCancel={onCancel} />,
  )
  return { user: userEvent.setup(), onSave, onCancel }
}

describe('ExampleSentenceForm', () => {
  it('starts empty when adding', () => {
    setup()

    expect(screen.getByLabelText('例文（英語）')).toHaveValue('')
    expect(screen.getByLabelText('例文の訳')).toHaveValue('')
  })

  it('starts with the current values when editing', () => {
    setup({ english_sentence: "I'm beat.", japanese_translation: 'へとへと' })

    expect(screen.getByLabelText('例文（英語）')).toHaveValue("I'm beat.")
    expect(screen.getByLabelText('例文の訳')).toHaveValue('へとへと')
  })

  it('saves trimmed values', async () => {
    const { user, onSave } = setup()

    await user.type(screen.getByLabelText('例文（英語）'), "  I'm so tired.  ")
    await user.type(screen.getByLabelText('例文の訳'), ' 超疲れた ')
    await user.click(screen.getByRole('button', { name: '保存' }))

    expect(onSave).toHaveBeenCalledWith({
      english_sentence: "I'm so tired.",
      japanese_translation: '超疲れた',
    })
  })

  it('requires both the sentence and its translation', async () => {
    const { user, onSave } = setup()

    await user.click(screen.getByRole('button', { name: '保存' }))

    expect(await screen.findByText('英語の例文を入力してください')).toBeInTheDocument()
    expect(screen.getByText('訳を入力してください')).toBeInTheDocument()
    expect(onSave).not.toHaveBeenCalled()
  })

  it('cancels', async () => {
    const { user, onCancel } = setup()

    await user.click(screen.getByRole('button', { name: 'キャンセル' }))

    expect(onCancel).toHaveBeenCalled()
  })
})
