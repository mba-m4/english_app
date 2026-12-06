import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { explainStudyItem } from '../../api/study'
import { renderWithQuery } from '../../test/render'
import type { AnswerExplanationAi, QuizItem } from '../../types/study'
import { AiExplanation } from './AiExplanation'

vi.mock('../../api/study')

const item: QuizItem = {
  study_item_id: 7,
  vocab_id: 70,
  quiz_type: 'ja_to_en',
  status: 'new',
  prompt: '最終的な',
  choices: ['final', 'finally', 'finish', 'fine'],
  example: "That's the _____ decision.",
  example_translation: 'それが最終決定だ。',
}

const explanation: AnswerExplanationAi = {
  point: '名詞 decision を修飾するので形容詞 final',
  grammar: 'the ___ decision: 冠詞と名詞の間は形容詞の位置',
  why_not: [
    { choice: 'finally', reason: '副詞「ついに」。名詞は修飾できない' },
    { choice: 'finish', reason: '動詞「終える」' },
  ],
  word_notes: 'final exam, final answer の形でよく使う',
  related: [{ expression: 'last', note: '順番で最後' }],
  cached: false,
}

beforeEach(() => {
  vi.mocked(explainStudyItem).mockReset()
  vi.mocked(explainStudyItem).mockResolvedValue(explanation)
})

describe('AiExplanation', () => {
  it('explains a missed question at once, with the question as it was shown', async () => {
    renderWithQuery(<AiExplanation item={item} selected="finally" result="incorrect" />)

    const card = await screen.findByRole('region', { name: 'AIの解説' })
    expect(card).toHaveTextContent('名詞 decision を修飾するので形容詞 final')
    expect(card).toHaveTextContent('冠詞と名詞の間は形容詞の位置')
    expect(card).toHaveTextContent('final exam, final answer')
    expect(card).toHaveTextContent('last')
    expect(explainStudyItem).toHaveBeenCalledWith(7, {
      quiz_type: 'ja_to_en',
      prompt: '最終的な',
      hint: "That's the _____ decision.（それが最終決定だ。）",
      choices: ['final', 'finally', 'finish', 'fine'],
      selected_answer: 'finally',
    })
  })

  it('marks the choice the learner picked among the wrong ones', async () => {
    renderWithQuery(<AiExplanation item={item} selected="finally" result="incorrect" />)

    const wrong = await screen.findByRole('list', { name: 'ほかの選択肢' })
    const picked = within(wrong).getByText('finally').closest('li')
    expect(picked).toHaveTextContent('あなたの答え')
    expect(within(wrong).getByText('finish').closest('li')).not.toHaveTextContent('あなたの答え')
  })

  it('explains a give-up at once too', async () => {
    renderWithQuery(<AiExplanation item={item} selected={null} result="skip" />)

    await screen.findByRole('region', { name: 'AIの解説' })
    expect(explainStudyItem).toHaveBeenCalledWith(
      7,
      expect.objectContaining({ selected_answer: null }),
    )
  })

  it('waits for a button after a right answer', async () => {
    const user = userEvent.setup()
    renderWithQuery(<AiExplanation item={item} selected="final" result="correct" />)

    expect(explainStudyItem).not.toHaveBeenCalled()
    await user.click(screen.getByRole('button', { name: 'AIの解説を見る' }))

    expect(await screen.findByRole('region', { name: 'AIの解説' })).toHaveTextContent(
      '形容詞 final',
    )
  })

  it('shows why it failed and lets the learner try again', async () => {
    const user = userEvent.setup()
    vi.mocked(explainStudyItem).mockRejectedValueOnce(new Error('APIキーが設定されていません'))
    renderWithQuery(<AiExplanation item={item} selected="finally" result="incorrect" />)

    expect(await screen.findByRole('alert')).toHaveTextContent('APIキーが設定されていません')
    await user.click(screen.getByRole('button', { name: 'もう一度' }))

    expect(await screen.findByRole('region', { name: 'AIの解説' })).toHaveTextContent(
      '形容詞 final',
    )
  })

  it('sends the cloze hint as it is', async () => {
    const cloze: QuizItem = {
      ...item,
      quiz_type: 'cloze',
      prompt: "That's the _____ decision.",
      hint: 'それが最終決定だ。',
      example: null,
    }
    renderWithQuery(<AiExplanation item={cloze} selected="finally" result="incorrect" />)

    await screen.findByRole('region', { name: 'AIの解説' })
    expect(explainStudyItem).toHaveBeenCalledWith(
      7,
      expect.objectContaining({ hint: 'それが最終決定だ。' }),
    )
  })
})
