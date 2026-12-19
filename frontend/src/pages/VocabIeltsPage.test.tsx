import { screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { listTopics } from '../api/ielts'
import { getStudyProgress } from '../api/study'
import { renderWithQuery } from '../test/render'
import { progress } from '../test/vocabFixtures'
import type { Topic } from '../types/ielts'
import { VocabIeltsPage } from './VocabIeltsPage'

vi.mock('../api/ielts')
vi.mock('../api/study')

const topics: Topic[] = [
  {
    id: 21,
    name: '教育',
    english: 'Education',
    count: 12,
    new_count: 4,
    words: [],
  },
  { id: 22, name: '環境', english: 'Environment', count: 0, new_count: 0, words: [] },
]

beforeEach(() => {
  vi.mocked(getStudyProgress).mockResolvedValue(progress)
})

afterEach(() => {
  vi.resetAllMocks()
})

describe('VocabIeltsPage', () => {
  it('shows a tile per topic with its words and progress', async () => {
    vi.mocked(listTopics).mockResolvedValue(topics)
    renderWithQuery(<VocabIeltsPage />)

    const education = await screen.findByRole('link', { name: /教育/ })
    expect(education).toHaveAttribute('href', '/vocab?tag_id=21')
    expect(education).toHaveTextContent('Education')
    expect(education).toHaveTextContent('12語')
    expect(screen.getByRole('link', { name: /環境/ })).toHaveTextContent('0語')
  })

  it('says how to have the topics filled while they are empty', async () => {
    vi.mocked(listTopics).mockResolvedValue(topics.map((t) => ({ ...t, count: 0 })))
    renderWithQuery(<VocabIeltsPage />)

    expect(await screen.findByText(/IELTS の語彙を用意して/)).toBeInTheDocument()
  })
})
