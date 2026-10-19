import { render as rtlRender, screen } from '@testing-library/react'
import type { ReactElement } from 'react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'
import type { ReviewResponse } from '../../types/study'
import { AnswerExplanation } from './AnswerExplanation'

const render = (ui: ReactElement) => rtlRender(<MemoryRouter>{ui}</MemoryRouter>)

const review: ReviewResponse = {
  study_item_id: 1,
  result: 'incorrect',
  correct_answer: "I'm beat.",
  interval_days: 1,
  due_date: '2026-10-20',
  status: 'weak',
  entry_id: 7,
  japanese_text: '疲れた',
  expression: {
    id: 11,
    english_text: "I'm beat.",
    formality: 'casual',
    nuance: '友達同士のくだけた「もうクタクタ」',
    source: 'ai',
    example_sentences: [
      {
        id: 5,
        english_sentence: "I'm beat. Let's just order pizza.",
        japanese_translation: 'もうクタクタ。ピザ頼もうよ',
      },
    ],
  },
}

describe('AnswerExplanation', () => {
  it('shows the phrase pair with formality, nuance and examples', () => {
    render(<AnswerExplanation review={review} />)

    const card = screen.getByRole('region', { name: '解説' })
    expect(card).toHaveTextContent('疲れた')
    expect(card).toHaveTextContent("I'm beat.")
    expect(card).toHaveTextContent('casual')
    expect(card).toHaveTextContent('友達同士のくだけた「もうクタクタ」')
    expect(card).toHaveTextContent("I'm beat. Let's just order pizza.")
    expect(card).toHaveTextContent('もうクタクタ。ピザ頼もうよ')
  })

  it('links to the entry detail page', () => {
    render(<AnswerExplanation review={review} />)

    expect(screen.getByRole('link', { name: '詳細を見る' })).toHaveAttribute('href', '/entries/7')
  })

  it('leaves out the nuance and examples when there are none', () => {
    render(
      <AnswerExplanation
        review={{
          ...review,
          expression: { ...review.expression, nuance: null, example_sentences: [] },
        }}
      />,
    )

    expect(screen.queryByText('例文')).not.toBeInTheDocument()
  })
})
