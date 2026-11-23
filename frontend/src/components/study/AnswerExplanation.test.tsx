import { render as rtlRender, screen } from '@testing-library/react'
import type { ReactElement } from 'react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'
import { beatDetail } from '../../test/vocabFixtures'
import type { ReviewResponse } from '../../types/study'
import { AnswerExplanation } from './AnswerExplanation'

const render = (ui: ReactElement) => rtlRender(<MemoryRouter>{ui}</MemoryRouter>)

const review: ReviewResponse = {
  study_item_id: 1,
  result: 'incorrect',
  correct_answer: 'beat',
  interval_days: 1,
  due_date: '2026-10-20',
  status: 'forgotten',
  vocab: beatDetail,
}

describe('AnswerExplanation', () => {
  it('explains the word with its level and meanings', () => {
    render(<AnswerExplanation review={review} />)

    const card = screen.getByRole('region', { name: '解説' })
    expect(card).toHaveTextContent('beat')
    expect(card).toHaveTextContent('B2')
    expect(card).toHaveTextContent('打ち負かす')
    expect(card).toHaveTextContent('くたくたの')
  })

  it('recalls the phrase the word was looked up in', () => {
    render(<AnswerExplanation review={review} />)

    const phrases = screen.getByRole('list', { name: '調べたフレーズ' })
    expect(phrases).toHaveTextContent("I'm beat.")
    expect(phrases).toHaveTextContent('くたくた')
    expect(phrases).toHaveTextContent("I'm beat. Let's order pizza.")
  })

  it('explains everything in place, without leaving the quiz', () => {
    render(
      <AnswerExplanation
        review={{
          ...review,
          vocab: {
            ...beatDetail,
            contexts: [
              {
                english_sentence: "I'm totally beat after that hike.",
                japanese_translation: 'あのハイキングの後でくたくた。',
                source: 'mcp',
                conversation_id: null,
              },
            ],
          },
        }}
      />,
    )

    expect(screen.queryByRole('link')).not.toBeInTheDocument()
    const chats = screen.getByRole('list', { name: '会話で出てきた文' })
    expect(chats).toHaveTextContent("I'm totally beat after that hike.")
    expect(chats).toHaveTextContent('あのハイキングの後でくたくた。')
    expect(screen.getByRole('region', { name: '解説' })).not.toHaveTextContent('「')
  })
})
