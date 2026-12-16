import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { explainVocab } from '../../api/vocab'
import { renderWithQuery } from '../../test/render'
import type { WordExplanationAi } from '../../types/vocab'
import { AiExplanation } from './AiExplanation'

vi.mock('../../api/vocab')

const explanation: WordExplanationAi = {
  point: 'final は「決定的な最後」',
  usage: '形容詞。the final decision のように名詞の前に置く',
  look_alikes: [{ word: 'finally', note: '副詞「ついに」。名詞は修飾できない' }],
  related: [{ expression: 'last', note: '順番で最後' }],
  cached: false,
}

beforeEach(() => {
  vi.mocked(explainVocab).mockReset()
  vi.mocked(explainVocab).mockResolvedValue(explanation)
})

describe('AiExplanation', () => {
  it('explains the word at once after a miss', async () => {
    renderWithQuery(<AiExplanation vocabId={70} result="incorrect" />)

    const card = await screen.findByRole('region', { name: 'AIの解説' })
    expect(card).toHaveTextContent('決定的な最後')
    expect(card).toHaveTextContent('名詞の前に置く')
    expect(card).toHaveTextContent('finally')
    expect(card).toHaveTextContent('副詞「ついに」')
    expect(card).toHaveTextContent('last')
    expect(explainVocab).toHaveBeenCalledWith(70)
  })

  it('explains at once after a give-up too', async () => {
    renderWithQuery(<AiExplanation vocabId={70} result="skip" />)

    expect(await screen.findByRole('region', { name: 'AIの解説' })).toBeInTheDocument()
  })

  it('waits for a button after a right answer', async () => {
    const user = userEvent.setup()
    renderWithQuery(<AiExplanation vocabId={70} result="correct" />)

    expect(explainVocab).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'AIの解説を見る' }))

    expect(await screen.findByRole('region', { name: 'AIの解説' })).toHaveTextContent('決定的')
  })

  it('waits for the button even after a miss when set never to explain by itself', async () => {
    const user = userEvent.setup()
    renderWithQuery(<AiExplanation vocabId={70} result="incorrect" auto="never" />)

    expect(explainVocab).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'AIの解説を見る' }))

    expect(await screen.findByRole('region', { name: 'AIの解説' })).toHaveTextContent('決定的')
  })

  it('explains after a right answer too when set always to explain', async () => {
    renderWithQuery(<AiExplanation vocabId={70} result="correct" auto="always" />)

    expect(await screen.findByRole('region', { name: 'AIの解説' })).toHaveTextContent('決定的')
  })

  it('shows why it failed and lets the learner try again', async () => {
    const user = userEvent.setup()
    vi.mocked(explainVocab).mockRejectedValueOnce(new Error('APIキーが設定されていません'))
    renderWithQuery(<AiExplanation vocabId={70} result="incorrect" />)

    expect(await screen.findByRole('alert')).toHaveTextContent('APIキーが設定されていません')
    await user.click(screen.getByRole('button', { name: 'もう一度' }))

    expect(await screen.findByRole('region', { name: 'AIの解説' })).toHaveTextContent('決定的')
  })
})
