import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getStudyOverview, reviewStudyItem, startStudySession } from '../api/study'
import { listTags } from '../api/tags'
import { renderWithQuery } from '../test/render'
import type { QuizItem, ReviewResponse, StudyOverview } from '../types/study'
import { StudyPage } from './StudyPage'

vi.mock('../api/study')
vi.mock('../api/tags')

const overview: StudyOverview = {
  total: 5,
  due_count: 2,
  status_counts: { new: 1, weak: 2, learning: 1, almost: 1, mastered: 0 },
  reviews_today: 7,
  daily_goal: 20,
  time_limit_seconds: null,
}

const quiz: QuizItem[] = [
  {
    study_item_id: 1,
    expression_id: 11,
    entry_id: 101,
    quiz_type: 'ja_to_en',
    status: 'weak',
    prompt: '疲れた',
    choices: ["I'm starving.", "I'm tired.", "He's so annoying.", 'This is awesome.'],
  },
  {
    study_item_id: 2,
    expression_id: 12,
    entry_id: 102,
    quiz_type: 'ja_to_en',
    status: 'new',
    prompt: 'むかつく',
    choices: ["He's so annoying.", "I'm tired.", "I'm sleepy.", 'This is awesome.'],
  },
]

function reviewed(overrides: Partial<ReviewResponse>): ReviewResponse {
  return {
    study_item_id: 1,
    result: 'correct',
    correct_answer: "I'm tired.",
    interval_days: 3,
    due_date: '2026-10-13',
    status: 'learning',
    ...overrides,
  }
}

async function start(user: ReturnType<typeof userEvent.setup>) {
  await user.click(await screen.findByRole('button', { name: '学習を始める' }))
  await screen.findByText('疲れた')
}

beforeEach(() => {
  vi.mocked(getStudyOverview).mockResolvedValue(overview)
  vi.mocked(startStudySession).mockResolvedValue(quiz)
  vi.mocked(listTags).mockResolvedValue([])
})

afterEach(() => {
  vi.useRealTimers()
  vi.resetAllMocks()
})

describe('StudyPage', () => {
  it('shows due reviews and counts per mastery level', async () => {
    renderWithQuery(<StudyPage />)

    expect(await screen.findByText('今日の復習 2件')).toBeInTheDocument()
    const weak = screen.getByRole('radio', { name: /苦手/ })
    expect(weak.closest('label')).toHaveTextContent('2')
    expect(screen.getByRole('radio', { name: /すべて/ })).toBeChecked()
  })

  it('shows progress toward the daily goal', async () => {
    renderWithQuery(<StudyPage />)

    expect(await screen.findByText('今日の目標 7 / 20問')).toBeInTheDocument()
    const bar = screen.getByRole('progressbar', { name: '今日の目標' })
    expect(bar).toHaveAttribute('aria-valuenow', '7')
    expect(bar).toHaveAttribute('aria-valuemax', '20')
    expect(screen.queryByText('目標達成！')).not.toBeInTheDocument()
  })

  it('celebrates once the daily goal is reached', async () => {
    vi.mocked(getStudyOverview).mockResolvedValue({ ...overview, reviews_today: 25 })

    renderWithQuery(<StudyPage />)

    expect(await screen.findByText('目標達成！')).toBeInTheDocument()
    expect(screen.getByRole('progressbar', { name: '今日の目標' })).toHaveAttribute(
      'aria-valuenow',
      '20',
    )
  })

  it('starts a session with the chosen range and direction', async () => {
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)

    await user.click(await screen.findByRole('radio', { name: /苦手/ }))
    await user.click(screen.getByRole('radio', { name: '英語 → 日本語' }))
    await user.click(screen.getByRole('button', { name: '学習を始める' }))

    await waitFor(() =>
      expect(startStudySession).toHaveBeenCalledWith({
        status: 'weak',
        limit: 20,
        quiz_type: 'en_to_ja',
        tag_id: undefined,
      }),
    )
  })

  it('limits the counts and the session to the chosen tag', async () => {
    vi.mocked(listTags).mockResolvedValue([
      { id: 3, name: '仕事', color: '#2F6E58', entry_count: 1 },
    ])
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    await screen.findByText('今日の復習 2件')
    expect(getStudyOverview).toHaveBeenLastCalledWith(undefined)

    vi.mocked(getStudyOverview).mockResolvedValue({
      ...overview,
      total: 1,
      due_count: 0,
      status_counts: { new: 1, weak: 0, learning: 0, almost: 0, mastered: 0 },
    })
    await user.selectOptions(await screen.findByLabelText('タグ'), '仕事')

    expect(await screen.findByText('今日の復習 0件')).toBeInTheDocument()
    expect(getStudyOverview).toHaveBeenLastCalledWith(3)

    await user.click(screen.getByRole('button', { name: '学習を始める' }))
    await waitFor(() =>
      expect(startStudySession).toHaveBeenCalledWith(expect.objectContaining({ tag_id: 3 })),
    )
  })

  it('keeps the tag select when the chosen tag has nothing to study', async () => {
    vi.mocked(listTags).mockResolvedValue([
      { id: 3, name: '仕事', color: '#2F6E58', entry_count: 1 },
    ])
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    await screen.findByText('今日の復習 2件')

    vi.mocked(getStudyOverview).mockResolvedValue({
      ...overview,
      total: 0,
      due_count: 0,
      status_counts: { new: 0, weak: 0, learning: 0, almost: 0, mastered: 0 },
    })
    await user.selectOptions(await screen.findByLabelText('タグ'), '仕事')

    expect(await screen.findByText('今日の復習 0件')).toBeInTheDocument()
    expect(screen.getByLabelText('タグ')).toHaveDisplayValue('仕事')
    expect(screen.queryByText(/まだ学習できるフレーズがありません/)).not.toBeInTheDocument()
  })

  it('hides the tag select when there are no tags', async () => {
    renderWithQuery(<StudyPage />)
    await screen.findByText('今日の復習 2件')

    expect(screen.queryByLabelText('タグ')).not.toBeInTheDocument()
  })

  it('grades an answer in place and moves to the next question', async () => {
    vi.mocked(reviewStudyItem).mockResolvedValue(reviewed({}))
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    await start(user)

    expect(screen.getByText('1 / 2')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: "I'm tired." }))

    expect(reviewStudyItem).toHaveBeenCalledWith(1, {
      quiz_type: 'ja_to_en',
      selected_answer: "I'm tired.",
      response_time_ms: expect.any(Number),
    })
    const feedback = await screen.findByRole('status')
    expect(feedback).toHaveTextContent('正解')
    expect(feedback).toHaveTextContent('次は3日後')
    expect(screen.getByRole('button', { name: "I'm starving." })).toBeDisabled()

    await user.click(screen.getByRole('button', { name: '次へ' }))

    expect(await screen.findByText('むかつく')).toBeInTheDocument()
    expect(screen.getByText('2 / 2')).toBeInTheDocument()
  })

  it('shows no timer when the time limit is unlimited', async () => {
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    await start(user)

    expect(screen.queryByRole('progressbar', { name: '残り時間' })).not.toBeInTheDocument()
  })

  it('counts down and gives up the question when time runs out', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    vi.mocked(getStudyOverview).mockResolvedValue({ ...overview, time_limit_seconds: 3 })
    vi.mocked(reviewStudyItem).mockResolvedValue(reviewed({ result: 'skip', interval_days: 1 }))
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    renderWithQuery(<StudyPage />)
    await start(user)

    const timer = screen.getByRole('progressbar', { name: '残り時間' })
    expect(timer).toHaveAttribute('aria-valuenow', '3')
    expect(screen.getByText('残り 3秒')).toBeInTheDocument()

    await act(() => vi.advanceTimersByTimeAsync(1000))
    expect(screen.getByText('残り 2秒')).toBeInTheDocument()
    expect(reviewStudyItem).not.toHaveBeenCalled()

    await act(() => vi.advanceTimersByTimeAsync(2000))
    expect(reviewStudyItem).toHaveBeenCalledWith(1, {
      quiz_type: 'ja_to_en',
      selected_answer: null,
      response_time_ms: expect.any(Number),
    })
    expect(await screen.findByRole('status')).toHaveTextContent('時間切れ')
  })

  it('stops the timer once the question is answered', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    vi.mocked(getStudyOverview).mockResolvedValue({ ...overview, time_limit_seconds: 3 })
    vi.mocked(reviewStudyItem).mockResolvedValue(reviewed({}))
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    renderWithQuery(<StudyPage />)
    await start(user)

    await user.click(screen.getByRole('button', { name: "I'm tired." }))
    await screen.findByRole('status')
    await act(() => vi.advanceTimersByTimeAsync(5000))

    expect(reviewStudyItem).toHaveBeenCalledTimes(1)
    expect(screen.queryByRole('progressbar', { name: '残り時間' })).not.toBeInTheDocument()
  })

  it('restarts the timer for the next question', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    vi.mocked(getStudyOverview).mockResolvedValue({ ...overview, time_limit_seconds: 5 })
    vi.mocked(reviewStudyItem).mockResolvedValue(reviewed({}))
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime })
    renderWithQuery(<StudyPage />)
    await start(user)

    await act(() => vi.advanceTimersByTimeAsync(2000))
    await user.click(screen.getByRole('button', { name: "I'm tired." }))
    await user.click(await screen.findByRole('button', { name: '次へ' }))

    await screen.findByText('むかつく')
    expect(screen.getByText('残り 5秒')).toBeInTheDocument()
  })

  it('shows the correct answer after a wrong one', async () => {
    vi.mocked(reviewStudyItem).mockResolvedValue(
      reviewed({ result: 'incorrect', interval_days: 1, status: 'weak' }),
    )
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    await start(user)

    await user.click(screen.getByRole('button', { name: "I'm starving." }))

    const feedback = await screen.findByRole('status')
    expect(feedback).toHaveTextContent('不正解')
    expect(feedback).toHaveTextContent("正解: I'm tired.")
  })

  it('sends no answer when the learner does not know', async () => {
    vi.mocked(reviewStudyItem).mockResolvedValue(reviewed({ result: 'skip', interval_days: 1 }))
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    await start(user)

    await user.click(screen.getByRole('button', { name: 'わからない' }))

    await waitFor(() =>
      expect(reviewStudyItem).toHaveBeenCalledWith(
        1,
        expect.objectContaining({ selected_answer: null }),
      ),
    )
  })

  it('summarises the session and lists the misses', async () => {
    vi.mocked(reviewStudyItem)
      .mockResolvedValueOnce(reviewed({}))
      .mockResolvedValueOnce(
        reviewed({ study_item_id: 2, result: 'incorrect', correct_answer: "He's so annoying." }),
      )
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    await start(user)

    await user.click(screen.getByRole('button', { name: "I'm tired." }))
    await user.click(await screen.findByRole('button', { name: '次へ' }))
    await user.click(await screen.findByRole('button', { name: "I'm sleepy." }))
    await user.click(await screen.findByRole('button', { name: '結果を見る' }))

    expect(await screen.findByText('2問中 1問正解')).toBeInTheDocument()
    const misses = screen.getByRole('list', { name: '間違えた問題' })
    expect(within(misses).getByRole('link', { name: /むかつく/ })).toHaveAttribute(
      'href',
      '/entries/102',
    )
    expect(within(misses).getByText("He's so annoying.")).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: '学習ホームに戻る' }))
    expect(await screen.findByRole('button', { name: '学習を始める' })).toBeInTheDocument()
  })

  it('says so when nothing matches the chosen range', async () => {
    vi.mocked(startStudySession).mockResolvedValue([])
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)

    await user.click(await screen.findByRole('button', { name: '学習を始める' }))

    expect(await screen.findByText('この範囲に出題できる項目がありません')).toBeInTheDocument()
  })

  it('asks to register phrases first when there is nothing to study', async () => {
    vi.mocked(getStudyOverview).mockResolvedValue({
      total: 0,
      due_count: 0,
      status_counts: { new: 0, weak: 0, learning: 0, almost: 0, mastered: 0 },
      reviews_today: 0,
      daily_goal: 20,
      time_limit_seconds: null,
    })

    renderWithQuery(<StudyPage />)

    expect(await screen.findByText(/まだ学習できるフレーズがありません/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: '学習を始める' })).not.toBeInTheDocument()
  })
})
