import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { SuggestedExpression } from '../types/ai'
import { SuggestionList } from './SuggestionList'

const suggestions: SuggestedExpression[] = [
  {
    english_text: "He's getting on my nerves.",
    formality: 'casual',
    nuance: '苛立ちが蓄積している感じ',
    example_sentence: 'That guy is really getting on my nerves lately.',
    example_translation: 'あいつ最近マジでむかつくんだよね',
    vocabulary: [],
  },
  {
    english_text: "He's so annoying.",
    formality: 'neutral',
    nuance: '角が立ちにくい言い方',
    example_sentence: "Honestly, he's so annoying.",
    example_translation: '正直、マジでむかつく',
    vocabulary: [],
  },
]

describe('SuggestionList', () => {
  it('renders each suggestion with formality, nuance and example', () => {
    render(<SuggestionList suggestions={suggestions} />)

    const [first] = screen.getAllByRole('listitem')
    const item = within(first)
    expect(item.getByText('casual')).toBeInTheDocument()
    expect(item.getByText('苛立ちが蓄積している感じ')).toBeInTheDocument()
    expect(item.getByText('That guy is really getting on my nerves lately.')).toBeInTheDocument()
    expect(item.getByText('あいつ最近マジでむかつくんだよね')).toBeInTheDocument()
  })

  it('lists every suggestion without selection controls', () => {
    render(<SuggestionList suggestions={suggestions} />)

    expect(screen.getAllByRole('listitem')).toHaveLength(2)
    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument()
  })
})
