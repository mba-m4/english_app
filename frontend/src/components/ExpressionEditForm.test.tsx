import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { Expression } from '../types/entry'
import { ExpressionEditForm } from './ExpressionEditForm'

const expression: Expression = {
  id: 101,
  english_text: "He's getting on my nerves.",
  formality: 'casual',
  nuance: '苛立ちが蓄積している感じ',
  source: 'ai',
  example_sentences: [],
}

function setup(overrides: Partial<Expression> = {}) {
  const onSave = vi.fn()
  const onCancel = vi.fn()
  render(
    <ExpressionEditForm
      expression={{ ...expression, ...overrides }}
      onSave={onSave}
      onCancel={onCancel}
    />,
  )
  return { user: userEvent.setup(), onSave, onCancel }
}

describe('ExpressionEditForm', () => {
  it('starts with the current values', () => {
    setup()

    expect(screen.getByLabelText('英語')).toHaveValue("He's getting on my nerves.")
    expect(screen.getByLabelText('フォーマル度')).toHaveValue('casual')
    expect(screen.getByLabelText('ニュアンス')).toHaveValue('苛立ちが蓄積している感じ')
  })

  it('saves trimmed values and turns an empty nuance into null', async () => {
    const { user, onSave } = setup()

    await user.clear(screen.getByLabelText('英語'))
    await user.type(screen.getByLabelText('英語'), "  He's driving me nuts.  ")
    await user.selectOptions(screen.getByLabelText('フォーマル度'), 'slang')
    await user.clear(screen.getByLabelText('ニュアンス'))
    await user.click(screen.getByRole('button', { name: '保存' }))

    expect(onSave).toHaveBeenCalledWith({
      english_text: "He's driving me nuts.",
      formality: 'slang',
      nuance: null,
    })
  })

  it('requires the English text', async () => {
    const { user, onSave } = setup()

    await user.clear(screen.getByLabelText('英語'))
    await user.click(screen.getByRole('button', { name: '保存' }))

    expect(await screen.findByText('英語を入力してください')).toBeInTheDocument()
    expect(onSave).not.toHaveBeenCalled()
  })

  it('can be cancelled', async () => {
    const { user, onCancel, onSave } = setup()

    await user.click(screen.getByRole('button', { name: 'キャンセル' }))

    expect(onCancel).toHaveBeenCalled()
    expect(onSave).not.toHaveBeenCalled()
  })
})
