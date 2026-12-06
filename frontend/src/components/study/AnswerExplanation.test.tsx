import { render as rtlRender, screen, within } from '@testing-library/react'
import type { ReactElement } from 'react'
import { MemoryRouter } from 'react-router'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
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

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('AnswerExplanation', () => {
  it('explains the word with its level and meanings', () => {
    render(<AnswerExplanation review={review} />)

    const card = screen.getByRole('region', { name: '解説' })
    expect(card).toHaveTextContent('beat')
    expect(card).toHaveTextContent('B2')
    expect(card).toHaveTextContent('打ち負かす')
    expect(card).toHaveTextContent('くたくたの')
  })

  it('shows how the word is pronounced', () => {
    render(<AnswerExplanation review={{ ...review, vocab: { ...beatDetail, ipa: 'biːt' } }} />)

    expect(screen.getByLabelText('発音記号')).toHaveTextContent('/biːt/')
  })

  it('recalls the phrase the word was looked up in', () => {
    vi.stubGlobal('speechSynthesis', { speak: vi.fn(), cancel: vi.fn() })
    render(<AnswerExplanation review={review} />)

    const examples = screen.getByRole('list', { name: '例文' })
    expect(examples).toHaveTextContent("I'm beat.")
    expect(examples).toHaveTextContent('くたくた')
    expect(examples).toHaveTextContent("I'm beat. Let's order pizza.")
    expect(within(examples).getAllByRole('button', { name: /を読み上げ/ })).toHaveLength(2)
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
                id: 1,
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
    const examples = screen.getByRole('list', { name: '例文' })
    expect(within(examples).getAllByRole('listitem')[0]).toHaveTextContent(
      "I'm totally beat after that hike.あのハイキングの後でくたくた。",
    )
    expect(screen.getByRole('region', { name: '解説' })).not.toHaveTextContent('「')
  })

  it('shows three examples and the rest on request', async () => {
    const many = Array.from({ length: 5 }, (_, i) => ({
      id: 2,
      english_sentence: `I'm beat number ${i}.`,
      japanese_translation: `くたくた${i}`,
      source: 'chat' as const,
      conversation_id: null,
    }))
    render(<AnswerExplanation review={{ ...review, vocab: { ...beatDetail, contexts: many } }} />)

    const examples = screen.getByRole('list', { name: '例文' })
    expect(within(examples).getAllByRole('listitem')).toHaveLength(3)
    await userEvent.click(screen.getByRole('button', { name: /ほかの例文（\d+件）/ }))
    expect(within(examples).getAllByRole('listitem').length).toBeGreaterThan(3)
  })
})
