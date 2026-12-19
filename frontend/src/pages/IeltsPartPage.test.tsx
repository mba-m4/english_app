import { screen, within } from '@testing-library/react'
import { Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getSyllabus } from '../api/curriculum'
import { listEssays, listPrompts } from '../api/ielts'
import { ielts } from '../test/curriculumFixtures'
import { gradedEssay, prompt, waitingEssay } from '../test/ieltsFixtures'
import { renderWithQuery } from '../test/render'
import { IeltsPartPage } from './IeltsPartPage'

vi.mock('../api/ielts')
vi.mock('../api/curriculum')

function setup() {
  renderWithQuery(
    <Routes>
      <Route path="/ielts/:part" element={<IeltsPartPage />} />
    </Routes>,
    { route: '/ielts/writing_task2' },
  )
}

beforeEach(() => {
  vi.mocked(getSyllabus).mockResolvedValue(ielts)
  vi.mocked(listPrompts).mockResolvedValue([prompt])
  vi.mocked(listEssays).mockResolvedValue([waitingEssay, gradedEssay])
})

afterEach(() => {
  vi.resetAllMocks()
})

describe('IeltsPartPage', () => {
  it('goes lesson, practice, then the essays written', async () => {
    setup()

    expect(await screen.findByRole('heading', { name: 'Writing Task 2' })).toBeInTheDocument()
    const regions = screen.getAllByRole('region').map((r) => r.getAttribute('aria-label'))
    expect(regions).toEqual(['講義', '練習', '書いたエッセイ'])
    expect(getSyllabus).toHaveBeenCalledWith('ielts')
  })

  it('opens each lesson', async () => {
    setup()

    const lessons = await screen.findByRole('region', { name: '講義' })
    expect(await within(lessons).findByRole('link', { name: /Task 2 の全体像/ })).toHaveAttribute(
      'href',
      '/lessons/31',
    )
  })

  it('offers each prompt to write on, with its type and how often it was written', async () => {
    setup()

    const practice = await screen.findByRole('region', { name: '練習' })
    const link = await within(practice).findByRole('link', { name: /start school very young/ })
    expect(link).toHaveAttribute('href', '/ielts/writing_task2/write/7')
    expect(link).toHaveTextContent('賛成・反対')
    expect(link).toHaveTextContent('1回')
    expect(practice).toHaveTextContent('40分・250語以上')
  })

  it('lists the essays, waiting ones marked', async () => {
    setup()

    const essays = await screen.findByRole('region', { name: '書いたエッセイ' })
    const [waiting, done] = await within(essays).findAllByRole('link')
    expect(waiting).toHaveAttribute('href', '/ielts/essays/12')
    expect(waiting).toHaveTextContent('採点待ち')
    expect(waiting).toHaveTextContent('262語')
    expect(done).toHaveTextContent('6.5')
  })

  it('says how to get lessons and prompts from Claude Desktop', async () => {
    vi.mocked(getSyllabus).mockResolvedValue({
      ...ielts,
      chapters: ielts.chapters.map((c) => ({ ...c, lessons: [] })),
    })
    vi.mocked(listPrompts).mockResolvedValue([])
    vi.mocked(listEssays).mockResolvedValue([])
    setup()

    const lessons = await screen.findByRole('region', { name: '講義' })
    expect(await within(lessons).findByText(/Task 2 の講義を作って/)).toBeInTheDocument()
    expect(
      await within(screen.getByRole('region', { name: '練習' })).findByText(/お題を5つ作って/),
    ).toBeInTheDocument()
  })
})
