import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { answerExercise } from '../../api/curriculum'
import { dueExercise, exercises } from '../../test/curriculumFixtures'
import { renderWithQuery } from '../../test/render'
import type { Exercise } from '../../types/curriculum'
import { ExerciseRunner } from './ExerciseRunner'

vi.mock('../../api/curriculum')

const right = { correct: true, answers: ['x'], explanation: 'なるほど', due_on: '2026-12-20' }

beforeEach(() => {
  vi.mocked(answerExercise).mockResolvedValue(right)
})

afterEach(() => {
  vi.resetAllMocks()
})

function run(items: Exercise[] = exercises) {
  renderWithQuery(
    <ExerciseRunner exercises={items} doneLink={{ to: '/grammar', label: '英文法へ' }} />,
  )
  return userEvent.setup()
}

describe('ExerciseRunner', () => {
  it('answers a choice with a tap and explains it', async () => {
    const user = run()

    expect(screen.getByText('1 / 5')).toBeInTheDocument()
    expect(screen.getByText('選択')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'is' }))

    expect(answerExercise).toHaveBeenCalledWith(1, 'is')
    expect(await screen.findByText('正解')).toBeInTheDocument()
    expect(screen.getByText('なるほど')).toBeInTheDocument()
  })

  it('types the blank and shows the expected answer after a miss', async () => {
    vi.mocked(answerExercise).mockResolvedValue({
      correct: false,
      answers: ['is', "'s"],
      explanation: 'the number of は単数',
      due_on: '2026-12-20',
    })
    const user = run([exercises[1]])

    await user.type(screen.getByRole('textbox', { name: '答え' }), 'are')
    await user.click(screen.getByRole('button', { name: '答える' }))

    expect(answerExercise).toHaveBeenCalledWith(2, 'are')
    expect(await screen.findByText('不正解')).toBeInTheDocument()
    expect(screen.getByText('正解: is')).toBeInTheDocument()
    expect(screen.getByText(/明日もう一度/)).toBeInTheDocument()
  })

  it('fixes a wrong sentence starting from the sentence itself, and says where it came from', async () => {
    const user = run([exercises[2]])

    expect(screen.getByText('12/18 の日記より')).toBeInTheDocument()
    const box = screen.getByRole('textbox', { name: '答え' })
    expect(box).toHaveValue('There is many disadvantages.')
    await user.clear(box)
    await user.type(box, 'There are many disadvantages.')
    await user.click(screen.getByRole('button', { name: '答える' }))

    expect(answerExercise).toHaveBeenCalledWith(3, 'There are many disadvantages.')
  })

  it('builds a sentence from tapped pieces, a tap taking one back', async () => {
    const user = run([exercises[3]])
    const pool = screen.getByRole('group', { name: '語句' })
    const pick = (name: string) => user.click(screen.getAllByRole('button', { name }).at(-1)!)

    await pick('in my office')
    await user.click(screen.getByRole('button', { name: 'in my office' }))
    expect(pool).toHaveTextContent('in my office')
    for (const piece of ['The people', 'in my office', 'are', 'kind']) await pick(piece)
    await user.click(screen.getByRole('button', { name: '答える' }))

    expect(answerExercise).toHaveBeenCalledWith(4, 'The people in my office are kind')
  })

  it('ends with the score and the ones to look at again', async () => {
    vi.mocked(answerExercise)
      .mockResolvedValueOnce(right)
      .mockResolvedValueOnce({ ...right, correct: false, answers: ['is'] })
    const user = run(exercises.slice(0, 2))

    await user.click(screen.getByRole('button', { name: 'is' }))
    await user.click(await screen.findByRole('button', { name: '次へ' }))
    await user.type(screen.getByRole('textbox', { name: '答え' }), 'are')
    await user.click(screen.getByRole('button', { name: '答える' }))
    await user.click(await screen.findByRole('button', { name: '結果を見る' }))

    expect(screen.getByText('2問中 1問正解')).toBeInTheDocument()
    expect(screen.getByRole('list', { name: '間違えた問題' })).toHaveTextContent('The number of')
    expect(screen.getByRole('link', { name: '英文法へ' })).toHaveAttribute('href', '/grammar')
  })

  it('names the lesson each review question comes from', () => {
    run([dueExercise])

    expect(screen.getByRole('link', { name: /第1章 2\. 主語と動詞の一致/ })).toHaveAttribute(
      'href',
      '/lessons/12',
    )
  })
})
