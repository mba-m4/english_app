import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import { addExample, deleteExample, updateExample } from '../api/examples'
import { renderWithQuery } from '../test/render'
import type { Expression } from '../types/entry'
import { ExampleSentenceList } from './ExampleSentenceList'

vi.mock('../api/examples')

const expression: Expression = {
  id: 101,
  english_text: "I'm tired.",
  formality: 'casual',
  nuance: null,
  source: 'ai',
  example_sentences: [
    { id: 7, english_sentence: "I'm so tired.", japanese_translation: '超疲れた' },
  ],
}

function setup() {
  const onChanged = vi.fn()
  renderWithQuery(<ExampleSentenceList expression={expression} onChanged={onChanged} />)
  return { user: userEvent.setup(), onChanged }
}

afterEach(() => {
  vi.resetAllMocks()
  vi.unstubAllGlobals()
})

describe('ExampleSentenceList', () => {
  it('shows each example with its translation', () => {
    setup()

    expect(screen.getByText("I'm so tired.")).toBeInTheDocument()
    expect(screen.getByText('超疲れた')).toBeInTheDocument()
  })

  it('adds an example', async () => {
    vi.mocked(addExample).mockResolvedValue({
      id: 8,
      english_sentence: "I'm beat.",
      japanese_translation: 'へとへと',
    })
    const { user, onChanged } = setup()

    await user.click(screen.getByRole('button', { name: "「I'm tired.」に例文を追加" }))
    await user.type(screen.getByLabelText('例文（英語）'), "I'm beat.")
    await user.type(screen.getByLabelText('例文の訳'), 'へとへと')
    await user.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() =>
      expect(addExample).toHaveBeenCalledWith(101, {
        english_sentence: "I'm beat.",
        japanese_translation: 'へとへと',
      }),
    )
    await waitFor(() => expect(onChanged).toHaveBeenCalled())
    expect(screen.queryByLabelText('例文（英語）')).not.toBeInTheDocument()
  })

  it('edits an example', async () => {
    vi.mocked(updateExample).mockResolvedValue({
      id: 7,
      english_sentence: "I'm so tired.",
      japanese_translation: 'マジ疲れた',
    })
    const { user, onChanged } = setup()

    await user.click(screen.getByRole('button', { name: "例文「I'm so tired.」を編集" }))
    expect(screen.getByLabelText('例文の訳')).toHaveValue('超疲れた')
    await user.clear(screen.getByLabelText('例文の訳'))
    await user.type(screen.getByLabelText('例文の訳'), 'マジ疲れた')
    await user.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() =>
      expect(updateExample).toHaveBeenCalledWith(7, {
        english_sentence: "I'm so tired.",
        japanese_translation: 'マジ疲れた',
      }),
    )
    await waitFor(() => expect(onChanged).toHaveBeenCalled())
  })

  it('deletes an example after confirmation', async () => {
    vi.stubGlobal(
      'confirm',
      vi.fn(() => true),
    )
    vi.mocked(deleteExample).mockResolvedValue()
    const { user, onChanged } = setup()

    await user.click(screen.getByRole('button', { name: "例文「I'm so tired.」を削除" }))

    await waitFor(() => expect(deleteExample).toHaveBeenCalledWith(7))
    await waitFor(() => expect(onChanged).toHaveBeenCalled())
  })

  it('keeps the example when deletion is not confirmed', async () => {
    vi.stubGlobal(
      'confirm',
      vi.fn(() => false),
    )
    const { user } = setup()

    await user.click(screen.getByRole('button', { name: "例文「I'm so tired.」を削除" }))

    expect(deleteExample).not.toHaveBeenCalled()
  })

  it('shows an error when saving fails', async () => {
    vi.mocked(addExample).mockRejectedValue(
      new ApiError(404, 'EXPRESSION_NOT_FOUND', '指定された表現が見つかりません'),
    )
    const { user } = setup()

    await user.click(screen.getByRole('button', { name: "「I'm tired.」に例文を追加" }))
    await user.type(screen.getByLabelText('例文（英語）'), 'x')
    await user.type(screen.getByLabelText('例文の訳'), 'x')
    await user.click(screen.getByRole('button', { name: '保存' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('指定された表現が見つかりません')
  })
})
