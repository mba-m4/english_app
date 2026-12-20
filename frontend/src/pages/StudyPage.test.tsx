import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { getStudyOverview, reviewStudyItem, startStudySession } from '../api/study'
import { listTopics } from '../api/ielts'
import { updateSettings } from '../api/settings'
import { listTags } from '../api/tags'
import { explainVocab, fillConfusables, fillPronunciations, getVocab } from '../api/vocab'
import { playResultSound } from '../lib/sound'
import { renderWithQuery } from '../test/render'
import type { QuizItem, ReviewResponse, StudyOverview } from '../types/study'
import type { VocabDetail } from '../types/vocab'
import { Link, Route, Routes } from 'react-router'
import { StudyPage } from './StudyPage'
import { VocabDetailPage } from './VocabDetailPage'

vi.mock('../api/study')
vi.mock('../api/settings')
vi.mock('../api/tags')
vi.mock('../api/vocab')
vi.mock('../lib/sound')
vi.mock('../api/ielts')

const overview: StudyOverview = {
  total: 5,
  due_count: 2,
  status_counts: { new: 1, forgotten: 2, learning: 2, remembered: 0 },
  reviews_today: 7,
  daily_goal: 20,
  time_limit_seconds: null,
  session_size: 20,
  auto_explanation: 'missed',
}

const quiz: QuizItem[] = [
  {
    study_item_id: 1,
    vocab_id: 101,
    quiz_type: 'ja_to_en',
    status: 'forgotten',
    prompt: '疲れた',
    choices: ["I'm starving.", "I'm tired.", "He's so annoying.", 'This is awesome.'],
  },
  {
    study_item_id: 2,
    vocab_id: 102,
    quiz_type: 'ja_to_en',
    status: 'new',
    prompt: 'むかつく',
    choices: ["He's so annoying.", "I'm tired.", "I'm sleepy.", 'This is awesome.'],
  },
]

function word(id: number, headword: string, meaning: string): VocabDetail {
  return {
    id,
    kind: 'word',
    headword,
    cefr: 'A2',
    meanings: [{ id, meaning_ja: meaning, part_of_speech: 'adjective' }],
    tags: [],
    occurrences: [],
    recall_state: 'new',
    contexts: [],
  }
}

function reviewed(overrides: Partial<ReviewResponse>): ReviewResponse {
  return {
    study_item_id: 1,
    result: 'correct',
    correct_answer: "I'm tired.",
    interval_days: 3,
    due_date: '2026-10-13',
    status: 'learning',
    vocab: word(101, "I'm tired.", '疲れた'),
    ...overrides,
  }
}

async function start(user: ReturnType<typeof userEvent.setup>) {
  await user.click(await screen.findByRole('button', { name: '学習を始める' }))
  await screen.findByText('疲れた')
}

beforeEach(() => {
  vi.mocked(getStudyOverview).mockResolvedValue(overview)
  vi.mocked(explainVocab).mockResolvedValue({
    point: 'AIのポイント',
    usage: '',
    look_alikes: [],
    related: [],
    cached: false,
  })
  vi.mocked(startStudySession).mockResolvedValue(quiz)
  vi.mocked(listTags).mockResolvedValue([])
  vi.mocked(fillPronunciations).mockResolvedValue({ filled: 0, remaining: 0 })
  vi.mocked(fillConfusables).mockResolvedValue({ filled: 0, remaining: 0 })
})

afterEach(() => {
  vi.useRealTimers()
  vi.resetAllMocks()
})

describe('StudyPage', () => {
  it('names an IELTS topic chosen from the menu as the range', async () => {
    vi.mocked(listTopics).mockResolvedValue([
      { id: 21, name: '教育', english: 'Education', count: 3, new_count: 3, words: [] },
    ])
    renderWithQuery(<StudyPage />, { route: '/study?tag_id=21' })

    const range = await screen.findByRole('combobox', { name: '学習する範囲' })
    await waitFor(() => expect(range).toHaveDisplayValue('IELTS 教育'))
  })

  it('offers the same four learning states as the word board', async () => {
    renderWithQuery(<StudyPage />)

    expect(await screen.findByText('今日の復習 2件')).toBeInTheDocument()
    const labels = screen.getAllByRole('radio').map((r) => r.closest('label')?.textContent ?? '')
    expect(labels.slice(0, 5).map((l) => l.replace(/\d+/g, '').trim())).toEqual([
      'すべて',
      '未学習',
      '覚えていない',
      '覚えかけ',
      '覚えた',
    ])
    const forgotten = screen.getByRole('radio', { name: /覚えていない/ })
    expect(forgotten.closest('label')).toHaveTextContent('2')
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

    await user.click(await screen.findByRole('radio', { name: /覚えていない/ }))
    await user.click(screen.getByRole('radio', { name: '英語 → 日本語' }))
    await user.click(screen.getByRole('button', { name: '学習を始める' }))

    await waitFor(() =>
      expect(startStudySession).toHaveBeenCalledWith({
        status: 'forgotten',
        limit: 20,
        quiz_type: 'en_to_ja',
        tag_id: undefined,
      }),
    )
  })

  it('starts with the number of questions from the settings', async () => {
    vi.mocked(getStudyOverview).mockResolvedValue({ ...overview, session_size: 15 })
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)

    expect(await screen.findByRole('spinbutton', { name: '1回の問題数' })).toHaveValue(15)
    await user.click(screen.getByRole('button', { name: '学習を始める' }))

    await waitFor(() =>
      expect(startStudySession).toHaveBeenCalledWith(expect.objectContaining({ limit: 15 })),
    )
  })

  it('steps the number of questions by 5 with the arrows, or takes any number typed', async () => {
    vi.mocked(updateSettings).mockResolvedValue({} as never)
    vi.mocked(getStudyOverview).mockResolvedValue({ ...overview, session_size: 13 })
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)

    await user.click(await screen.findByRole('button', { name: '1回の問題数を増やす' }))
    expect(updateSettings).toHaveBeenLastCalledWith({ session_size: 15 })
    await user.click(screen.getByRole('button', { name: '1回の問題数を減らす' }))
    expect(updateSettings).toHaveBeenLastCalledWith({ session_size: 10 })

    const count = screen.getByRole('spinbutton', { name: '1回の問題数' })
    await user.clear(count)
    await user.type(count, '17{Enter}')
    expect(updateSettings).toHaveBeenLastCalledWith({ session_size: 17 })
  })

  it('keeps the number of questions within 1 to 100', async () => {
    vi.mocked(updateSettings).mockResolvedValue({} as never)
    vi.mocked(getStudyOverview).mockResolvedValue({ ...overview, session_size: 100 })
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)

    expect(await screen.findByRole('button', { name: '1回の問題数を増やす' })).toBeDisabled()
    const count = screen.getByRole('spinbutton', { name: '1回の問題数' })
    await user.clear(count)
    await user.type(count, '500{Enter}')
    expect(count).toHaveValue(100)
    expect(updateSettings).not.toHaveBeenCalled()
  })

  it('sets a time limit in seconds, or none', async () => {
    vi.mocked(updateSettings).mockResolvedValue({} as never)
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)

    const none = await screen.findByRole('button', { name: '制限時間なし' })
    expect(none).toHaveAttribute('aria-pressed', 'true')
    await user.click(screen.getByRole('button', { name: '1問の制限時間を増やす' }))
    expect(updateSettings).toHaveBeenLastCalledWith({ time_limit_seconds: 5 })

    const seconds = screen.getByRole('spinbutton', { name: '1問の制限時間' })
    await user.clear(seconds)
    await user.type(seconds, '12{Enter}')
    expect(updateSettings).toHaveBeenLastCalledWith({ time_limit_seconds: 12 })

    await user.click(none)
    expect(updateSettings).toHaveBeenLastCalledWith({ time_limit_seconds: null })
  })

  it('changes the daily goal from the goal ring', async () => {
    vi.mocked(updateSettings).mockResolvedValue({} as never)
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)

    await user.click(await screen.findByRole('button', { name: '目標を変える' }))
    const goal = screen.getByRole('spinbutton', { name: '1日の目標（問）' })
    await user.clear(goal)
    await user.type(goal, '30{Enter}')

    expect(updateSettings).toHaveBeenCalledWith({ daily_goal: 30 })
  })

  it('studies the slice of the word book given in the URL', async () => {
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />, { route: '/study?kind=word&cefr=B1&tag_id=3' })

    expect(await screen.findByText('今日の復習 2件')).toBeInTheDocument()
    expect(getStudyOverview).toHaveBeenLastCalledWith({ kind: 'word', cefr: 'B1', tagId: 3 })

    await user.click(screen.getByRole('button', { name: '学習を始める' }))
    await waitFor(() =>
      expect(startStudySession).toHaveBeenCalledWith(
        expect.objectContaining({ kind: 'word', cefr: 'B1', tag_id: 3 }),
      ),
    )
  })

  it('studies the words registered today', async () => {
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />, { route: '/study?added=today' })

    expect(await screen.findByLabelText('学習する範囲')).toHaveDisplayValue('今日登録した単語')
    await user.click(await screen.findByRole('button', { name: '学習を始める' }))
    await waitFor(() =>
      expect(startStudySession).toHaveBeenCalledWith(expect.objectContaining({ added: 'today' })),
    )
  })

  it('shows the range from the URL in the range picker', async () => {
    renderWithQuery(<StudyPage />, { route: '/study?cefr=B1' })

    expect(await screen.findByLabelText('学習する範囲')).toHaveDisplayValue('CEFR B1')
  })

  it('studies the whole word book without a slice', async () => {
    renderWithQuery(<StudyPage />)

    await screen.findByText('今日の復習 2件')
    expect(getStudyOverview).toHaveBeenLastCalledWith({})
    expect(screen.getByLabelText('学習する範囲')).toHaveDisplayValue('すべて（単語と熟語）')
  })

  it('picks the range on the study page itself: a level, a scene or today', async () => {
    vi.mocked(listTags).mockResolvedValue([
      { id: 3, name: '旅行', color: '#2F6E58', entry_count: 0, vocab_count: 5 },
    ])
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    const picker = await screen.findByLabelText('学習する範囲')

    await user.selectOptions(picker, 'CEFR A2')
    await waitFor(() => expect(getStudyOverview).toHaveBeenLastCalledWith({ cefr: 'A2' }))

    await user.selectOptions(picker, await screen.findByRole('option', { name: '旅行' }))
    await waitFor(() => expect(getStudyOverview).toHaveBeenLastCalledWith({ tagId: 3 }))

    await user.selectOptions(picker, '今日登録した単語')
    await waitFor(() => expect(getStudyOverview).toHaveBeenLastCalledWith({ added: 'today' }))
    await user.click(screen.getByRole('button', { name: '学習を始める' }))
    await waitFor(() =>
      expect(startStudySession).toHaveBeenCalledWith(expect.objectContaining({ added: 'today' })),
    )
  })

  it('keeps the study home when the slice has nothing to study', async () => {
    vi.mocked(getStudyOverview).mockResolvedValue({
      ...overview,
      total: 0,
      due_count: 0,
      status_counts: { new: 0, forgotten: 0, learning: 0, remembered: 0 },
    })
    renderWithQuery(<StudyPage />, { route: '/study?cefr=C2' })

    expect(await screen.findByText('今日の復習 0件')).toBeInTheDocument()
    expect(screen.queryByText(/まだ学習できる単語がありません/)).not.toBeInTheDocument()
  })

  it('asks in plain Japanese with the answer blanked in an example', async () => {
    vi.mocked(startStudySession).mockResolvedValue([
      { ...quiz[0], example: "I'm so _____ today.", example_translation: '今日すごく疲れた' },
      quiz[1],
    ])
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    await start(user)

    const prompt = screen.getByText('疲れた')
    expect(prompt.closest('p')).not.toHaveTextContent('「')
    expect(screen.queryByText('英語でなんて言う？')).not.toBeInTheDocument()
    const example = screen.getByRole('figure', { name: '例文' })
    expect(example).toHaveTextContent("I'm so _____ today.")
    expect(example).toHaveTextContent('今日すごく疲れた')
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
      reviewed({ result: 'incorrect', interval_days: 1, status: 'forgotten' }),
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
        reviewed({
          study_item_id: 2,
          result: 'incorrect',
          correct_answer: "He's so annoying.",
          vocab: word(102, 'annoying', 'むかつく'),
        }),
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
      '/vocab/102',
    )
    expect(within(misses).getByText('annoying')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: '終わる' }))
    expect(await screen.findByRole('button', { name: '学習を始める' })).toBeInTheDocument()
  })

  it('leaves the AI explanation to the button when set never to make it by itself', async () => {
    vi.mocked(getStudyOverview).mockResolvedValue({ ...overview, auto_explanation: 'never' })
    vi.mocked(reviewStudyItem).mockResolvedValue(reviewed({ result: 'incorrect' }))
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    await start(user)

    await user.click(screen.getByRole('button', { name: "I'm starving." }))

    expect(await screen.findByRole('button', { name: 'AIの解説を見る' })).toBeInTheDocument()
    expect(explainVocab).not.toHaveBeenCalled()
  })

  it('comes back to the summary from a missed word', async () => {
    vi.mocked(reviewStudyItem)
      .mockResolvedValueOnce(reviewed({}))
      .mockResolvedValueOnce(
        reviewed({
          study_item_id: 2,
          result: 'incorrect',
          correct_answer: "He's so annoying.",
          vocab: word(102, 'annoying', 'むかつく'),
        }),
      )
    vi.mocked(getVocab).mockResolvedValue(word(102, 'annoying', 'むかつく'))
    const user = userEvent.setup()
    renderWithQuery(
      <>
        <Link to="/study">学習タブ</Link>
        <Routes>
          <Route path="/study" element={<StudyPage />} />
          <Route path="/vocab/:id" element={<VocabDetailPage />} />
        </Routes>
      </>,
      { route: '/study' },
    )
    await start(user)
    await user.click(screen.getByRole('button', { name: "I'm tired." }))
    await user.click(await screen.findByRole('button', { name: '次へ' }))
    await user.click(await screen.findByRole('button', { name: "I'm sleepy." }))
    await user.click(await screen.findByRole('button', { name: '結果を見る' }))

    const misses = await screen.findByRole('list', { name: '間違えた問題' })
    await user.click(within(misses).getByRole('link', { name: /むかつく/ }))
    await user.click(await screen.findByRole('link', { name: '← 結果に戻る' }))

    expect(await screen.findByText('2問中 1問正解')).toBeInTheDocument()
    expect(screen.getByRole('list', { name: '間違えた問題' })).toHaveTextContent('annoying')

    // Opening the study tab afresh starts from the beginning, not the old results.
    await user.click(screen.getByRole('link', { name: '学習タブ' }))
    expect(await screen.findByRole('button', { name: '学習を始める' })).toBeInTheDocument()
  })

  it('retries only the missed questions from the summary', async () => {
    vi.mocked(reviewStudyItem)
      .mockResolvedValueOnce(reviewed({}))
      .mockResolvedValueOnce(
        reviewed({
          study_item_id: 2,
          result: 'incorrect',
          correct_answer: "He's so annoying.",
          vocab: word(102, 'annoying', 'むかつく'),
        }),
      )
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    await start(user)
    await user.click(screen.getByRole('button', { name: "I'm tired." }))
    await user.click(await screen.findByRole('button', { name: '次へ' }))
    await user.click(await screen.findByRole('button', { name: "I'm sleepy." }))
    await user.click(await screen.findByRole('button', { name: '結果を見る' }))

    await user.click(await screen.findByRole('button', { name: '間違えた1問をもう一度' }))

    expect(await screen.findByText('むかつく')).toBeInTheDocument()
    expect(screen.getByText('1 / 1')).toBeInTheDocument()
    expect(startStudySession).toHaveBeenCalledTimes(1)
  })

  it('offers no retry when everything was right', async () => {
    vi.mocked(reviewStudyItem).mockResolvedValue(reviewed({}))
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    await start(user)
    await user.click(screen.getByRole('button', { name: "I'm tired." }))
    await user.click(await screen.findByRole('button', { name: '次へ' }))
    await user.click(await screen.findByRole('button', { name: "He's so annoying." }))
    await user.click(await screen.findByRole('button', { name: '結果を見る' }))

    expect(await screen.findByText('2問中 2問正解')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /もう一度/ })).not.toBeInTheDocument()
  })

  it('shows progress through the session', async () => {
    vi.mocked(reviewStudyItem).mockResolvedValue(reviewed({}))
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    await start(user)

    const bar = screen.getByRole('progressbar', { name: '進み具合' })
    expect(bar).toHaveAttribute('aria-valuenow', '0')
    expect(bar).toHaveAttribute('aria-valuemax', '2')
    expect(screen.getByText('1 / 2')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: "I'm tired." }))

    await waitFor(() => expect(bar).toHaveAttribute('aria-valuenow', '1'))
  })

  it('shows a streak once two answers in a row are right', async () => {
    vi.mocked(startStudySession).mockResolvedValue([
      quiz[0],
      quiz[1],
      { ...quiz[0], study_item_id: 9 },
    ])
    vi.mocked(reviewStudyItem).mockResolvedValue(reviewed({}))
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    await start(user)

    await user.click(screen.getByRole('button', { name: "I'm tired." }))
    expect(screen.queryByText(/連続正解中/)).not.toBeInTheDocument()
    await user.click(await screen.findByRole('button', { name: '次へ' }))
    await user.click(await screen.findByRole('button', { name: "He's so annoying." }))

    expect(await screen.findByText('2問連続正解中')).toBeInTheDocument()
  })

  it('asks before stopping with ✕; the answers so far are already saved', async () => {
    vi.mocked(reviewStudyItem).mockResolvedValue(reviewed({}))
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    await start(user)

    await user.click(screen.getByRole('button', { name: "I'm tired." }))
    await screen.findByRole('button', { name: '次へ' })
    await user.click(screen.getByRole('button', { name: '学習をやめる' }))

    const dialog = screen.getByRole('alertdialog', { name: '学習を中断しますか？' })
    expect(dialog).toHaveTextContent('ここまでの1問の結果は保存されています')
    await user.click(within(dialog).getByRole('button', { name: '中断する' }))

    expect(await screen.findByText('1問中 1問正解')).toBeInTheDocument()
  })

  it('keeps going when the learner changes their mind', async () => {
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    await start(user)

    await user.click(screen.getByRole('button', { name: '学習をやめる' }))
    await user.click(screen.getByRole('button', { name: '続ける' }))

    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument()
    expect(screen.getByText('1 / 2')).toBeInTheDocument()
  })

  it("starts the test at once from today's menu: due reviews first, then new words", async () => {
    vi.mocked(getStudyOverview).mockResolvedValue({ ...overview, session_size: 15 })
    renderWithQuery(<StudyPage />, { route: '/study?start=today' })

    expect(await screen.findByText('疲れた')).toBeInTheDocument()
    expect(startStudySession).toHaveBeenCalledWith(
      expect.objectContaining({ status: 'all', limit: 15, quiz_type: 'ja_to_en' }),
    )
  })

  it("starts today's test only once: stopping it shows the study home", async () => {
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />, { route: '/study?start=today' })
    await screen.findByText('疲れた')

    await user.click(screen.getByRole('button', { name: '学習をやめる' }))
    await user.click(screen.getByRole('button', { name: '中断する' }))

    expect(await screen.findByRole('button', { name: '学習を始める' })).toBeInTheDocument()
    expect(startStudySession).toHaveBeenCalledTimes(1)
  })

  it('goes back to the study home when stopped before any answer', async () => {
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    await start(user)

    await user.click(screen.getByRole('button', { name: '学習をやめる' }))
    await user.click(screen.getByRole('button', { name: '中断する' }))

    expect(await screen.findByRole('button', { name: '学習を始める' })).toBeInTheDocument()
    expect(reviewStudyItem).not.toHaveBeenCalled()
  })

  it('asks the same when the browser goes back', async () => {
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    await start(user)

    act(() => {
      window.dispatchEvent(new PopStateEvent('popstate'))
    })

    expect(screen.getByRole('alertdialog', { name: '学習を中断しますか？' })).toBeInTheDocument()
    expect(screen.getByText('1 / 2')).toBeInTheDocument()
  })

  it('says so when nothing matches the chosen range', async () => {
    vi.mocked(startStudySession).mockResolvedValue([])
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)

    await user.click(await screen.findByRole('button', { name: '学習を始める' }))

    expect(await screen.findByText('この範囲に出題できる項目がありません')).toBeInTheDocument()
  })

  it('asks to translate something first when there is nothing to study', async () => {
    vi.mocked(getStudyOverview).mockResolvedValue({
      total: 0,
      due_count: 0,
      status_counts: { new: 0, forgotten: 0, learning: 0, remembered: 0 },
      reviews_today: 0,
      daily_goal: 20,
      time_limit_seconds: null,
      session_size: 20,
      auto_explanation: 'missed',
    })

    renderWithQuery(<StudyPage />)

    expect(await screen.findByText(/まだ学習できる単語がありません/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: '翻訳' })).toHaveAttribute('href', '/new')
    expect(screen.queryByRole('button', { name: '学習を始める' })).not.toBeInTheDocument()
  })
})

describe('StudyPage read aloud', () => {
  it('offers to read the English answer aloud after answering', async () => {
    vi.stubGlobal('speechSynthesis', { speak: vi.fn(), cancel: vi.fn() })
    vi.mocked(reviewStudyItem).mockResolvedValue(reviewed({ result: 'incorrect' }))
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)
    await start(user)

    expect(screen.queryByRole('button', { name: /を読み上げ/ })).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: "I'm starving." }))

    expect(
      await screen.findByRole('button', { name: "「I'm tired.」を読み上げ" }),
    ).toBeInTheDocument()
    vi.unstubAllGlobals()
  })
})

describe('StudyPage listening quiz', () => {
  const listeningQuiz: QuizItem[] = [
    {
      ...quiz[0],
      quiz_type: 'en_to_ja',
      prompt: "I'm tired.",
      choices: ['疲れた', 'むかつく', 'おなかすいた', '眠い'],
    },
  ]

  class FakeUtterance {
    lang = ''
    text: string
    constructor(text: string) {
      this.text = text
    }
  }

  function stubSpeech() {
    const speech = { speak: vi.fn(), cancel: vi.fn() }
    vi.stubGlobal('speechSynthesis', speech)
    vi.stubGlobal('SpeechSynthesisUtterance', FakeUtterance)
    return speech
  }

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('says why the audio did not play, so it can be fixed', async () => {
    const speech = stubSpeech()
    // The browser refuses every line (as Chrome does without a tap).
    speech.speak.mockImplementation((u: { onerror?: (e: { error: string }) => void }) =>
      u.onerror?.({ error: 'not-allowed' }),
    )
    vi.mocked(startStudySession).mockResolvedValue(listeningQuiz)
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)

    await user.click(await screen.findByRole('radio', { name: '聞き取り（英語音声 → 日本語）' }))
    await user.click(screen.getByRole('button', { name: '学習を始める' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('音声を再生できませんでした')
    expect(screen.getByRole('alert')).toHaveTextContent('not-allowed')
  })

  it('is not offered when the browser cannot speak', async () => {
    renderWithQuery(<StudyPage />)

    await screen.findByRole('button', { name: '学習を始める' })
    expect(screen.queryByRole('radio', { name: /聞き取り/ })).not.toBeInTheDocument()
  })

  it('plays the English instead of showing it until answered', async () => {
    const speech = stubSpeech()
    vi.mocked(startStudySession).mockResolvedValue(listeningQuiz)
    vi.mocked(reviewStudyItem).mockResolvedValue(
      reviewed({ result: 'correct', correct_answer: '疲れた' }),
    )
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)

    await user.click(await screen.findByRole('radio', { name: '聞き取り（英語音声 → 日本語）' }))
    await user.click(screen.getByRole('button', { name: '学習を始める' }))

    await screen.findByRole('button', { name: '疲れた' })
    expect(startStudySession).toHaveBeenCalledWith(
      expect.objectContaining({ quiz_type: 'en_to_ja' }),
    )
    expect(screen.queryByText("I'm tired.")).not.toBeInTheDocument()
    // Not an iPhone, so no silent unlock line: just the question.
    const spoken = () => speech.speak.mock.calls.map((c) => (c[0] as FakeUtterance).text)
    // Each line is spoken a moment after the queue is cleared.
    await waitFor(() => expect(spoken()).toEqual(["I'm tired."]))

    await user.click(screen.getByRole('button', { name: 'もう一度聞く' }))
    await waitFor(() => expect(spoken()).toEqual(["I'm tired.", "I'm tired."]))

    await user.click(screen.getByRole('button', { name: '疲れた' }))
    await screen.findByRole('region', { name: '解説' })
    // Revealed as the prompt and again in the explanation card.
    expect(screen.getAllByText("I'm tired.")).toHaveLength(2)
  })
})

describe('StudyPage flashcards', () => {
  const cards: QuizItem[] = [
    { ...quiz[0], quiz_type: 'flashcard', choices: [], answer: "I'm tired." },
    { ...quiz[1], quiz_type: 'flashcard', choices: [], answer: "He's so annoying." },
  ]

  async function startFlashcards(user: ReturnType<typeof userEvent.setup>) {
    vi.mocked(startStudySession).mockResolvedValue(cards)
    renderWithQuery(<StudyPage />)
    await user.click(await screen.findByRole('radio', { name: 'フラッシュカード（自己採点）' }))
    await user.click(screen.getByRole('button', { name: '学習を始める' }))
    await screen.findByText('疲れた')
  }

  it('hides the answer until the card is flipped', async () => {
    const user = userEvent.setup()
    await startFlashcards(user)

    expect(startStudySession).toHaveBeenCalledWith(
      expect.objectContaining({ quiz_type: 'flashcard' }),
    )
    expect(screen.queryByText("I'm tired.")).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: '覚えてた' })).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: '答えを見る' }))

    expect(screen.getByText("I'm tired.")).toBeInTheDocument()
    for (const name of ['もう一度', '難しい', '覚えてた', '簡単']) {
      expect(screen.getByRole('button', { name })).toBeInTheDocument()
    }
  })

  it('sends the self grade and shows the explanation', async () => {
    vi.mocked(reviewStudyItem).mockResolvedValue(reviewed({ result: 'correct', interval_days: 1 }))
    const user = userEvent.setup()
    await startFlashcards(user)

    await user.click(screen.getByRole('button', { name: '答えを見る' }))
    await user.click(screen.getByRole('button', { name: '簡単' }))

    await waitFor(() =>
      expect(reviewStudyItem).toHaveBeenCalledWith(
        1,
        expect.objectContaining({ quiz_type: 'flashcard', self_grade: 'easy' }),
      ),
    )
    expect(await screen.findByRole('region', { name: '解説' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: '簡単' })).not.toBeInTheDocument()
  })

  it('offers no skip and no time limit for flashcards', async () => {
    vi.mocked(getStudyOverview).mockResolvedValue({ ...overview, time_limit_seconds: 5 })
    const user = userEvent.setup()
    await startFlashcards(user)

    expect(screen.queryByRole('button', { name: 'わからない' })).not.toBeInTheDocument()
    expect(screen.queryByRole('progressbar', { name: '残り時間' })).not.toBeInTheDocument()
  })
})

describe('StudyPage cloze quiz', () => {
  it('shows the blanked example with its translation and sends the chosen phrase', async () => {
    vi.mocked(startStudySession).mockResolvedValue([
      {
        ...quiz[0],
        quiz_type: 'cloze',
        prompt: "_____, let's go home.",
        hint: '疲れた、帰ろう',
        choices: ["I'm beat", "I'm sleepy", 'No way', 'Exactly'],
      },
    ])
    vi.mocked(reviewStudyItem).mockResolvedValue(reviewed({ correct_answer: "I'm beat" }))
    const user = userEvent.setup()
    renderWithQuery(<StudyPage />)

    await user.click(await screen.findByRole('radio', { name: '穴埋め（フレーズ）' }))
    await user.click(screen.getByRole('button', { name: '学習を始める' }))

    expect(await screen.findByText("_____, let's go home.")).toBeInTheDocument()
    expect(screen.getByText('疲れた、帰ろう')).toBeInTheDocument()
    expect(startStudySession).toHaveBeenCalledWith(expect.objectContaining({ quiz_type: 'cloze' }))

    await user.click(screen.getByRole('button', { name: "I'm beat" }))

    await waitFor(() =>
      expect(reviewStudyItem).toHaveBeenCalledWith(
        1,
        expect.objectContaining({ quiz_type: 'cloze', selected_answer: "I'm beat" }),
      ),
    )
  })
})

describe('StudyPage speaking quiz', () => {
  class FakeRecognition {
    static transcript: string | null = "I'm tired"
    lang = ''
    interimResults = true
    maxAlternatives = 1
    onresult: ((event: unknown) => void) | null = null
    onerror: ((event: { error: string }) => void) | null = null
    onend: (() => void) | null = null
    start() {
      if (FakeRecognition.transcript === null) this.onerror?.({ error: 'no-speech' })
      else this.onresult?.({ results: [[{ transcript: FakeRecognition.transcript }]] })
      this.onend?.()
    }
  }

  afterEach(() => {
    vi.unstubAllGlobals()
    FakeRecognition.transcript = "I'm tired"
  })

  async function startSpeaking(user: ReturnType<typeof userEvent.setup>) {
    vi.stubGlobal('SpeechRecognition', FakeRecognition)
    vi.mocked(startStudySession).mockResolvedValue([
      { ...quiz[0], quiz_type: 'speaking', choices: [] },
    ])
    renderWithQuery(<StudyPage />)
    await user.click(await screen.findByRole('radio', { name: '発話（英語で話す）' }))
    await user.click(screen.getByRole('button', { name: '学習を始める' }))
    await screen.findByText('疲れた')
  }

  it('is not offered when the browser cannot listen', async () => {
    renderWithQuery(<StudyPage />)

    await screen.findByRole('button', { name: '学習を始める' })
    expect(screen.queryByRole('radio', { name: /発話/ })).not.toBeInTheDocument()
  })

  it('sends what was heard and shows it', async () => {
    vi.mocked(reviewStudyItem).mockResolvedValue(reviewed({ result: 'correct' }))
    const user = userEvent.setup()
    await startSpeaking(user)

    await user.click(screen.getByRole('button', { name: '🎤 話す' }))

    await waitFor(() =>
      expect(reviewStudyItem).toHaveBeenCalledWith(
        1,
        expect.objectContaining({ quiz_type: 'speaking', selected_answer: "I'm tired" }),
      ),
    )
    expect(screen.getByText("聞き取った英語: I'm tired")).toBeInTheDocument()
    expect(await screen.findByRole('status')).toHaveTextContent('正解！')
  })

  it('lets the learner try again when nothing was heard', async () => {
    FakeRecognition.transcript = null
    const user = userEvent.setup()
    await startSpeaking(user)

    await user.click(screen.getByRole('button', { name: '🎤 話す' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('聞き取れませんでした')
    expect(reviewStudyItem).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: '🎤 話す' })).toBeEnabled()
  })
})

describe('StudyPage typing quiz', () => {
  const typingQuiz: QuizItem[] = [
    { ...quiz[0], quiz_type: 'ja_to_en_input', choices: [] },
    { ...quiz[1], quiz_type: 'ja_to_en_input', choices: [] },
  ]

  async function startTyping(user: ReturnType<typeof userEvent.setup>) {
    vi.mocked(startStudySession).mockResolvedValue(typingQuiz)
    renderWithQuery(<StudyPage />)
    await user.click(await screen.findByRole('radio', { name: '日本語 → 英語（入力）' }))
    await user.click(screen.getByRole('button', { name: '学習を始める' }))
    await screen.findByText('疲れた')
  }

  it('starts a typing session', async () => {
    const user = userEvent.setup()
    await startTyping(user)

    expect(startStudySession).toHaveBeenCalledWith(
      expect.objectContaining({ quiz_type: 'ja_to_en_input' }),
    )
    expect(screen.getByRole('textbox', { name: '英語で答える' })).toHaveFocus()
  })

  it('sends the typed answer and shows the result', async () => {
    vi.mocked(reviewStudyItem).mockResolvedValue(reviewed({ result: 'correct' }))
    const user = userEvent.setup()
    await startTyping(user)

    await user.type(screen.getByRole('textbox', { name: '英語で答える' }), "i'm tired{Enter}")

    await waitFor(() =>
      expect(reviewStudyItem).toHaveBeenCalledWith(
        1,
        expect.objectContaining({ quiz_type: 'ja_to_en_input', selected_answer: "i'm tired" }),
      ),
    )
    expect(await screen.findByRole('status')).toHaveTextContent('正解！')
    expect(screen.getByRole('textbox', { name: '英語で答える' })).toHaveAttribute('readonly')
  })

  it('shows the typed answer next to the right one when wrong', async () => {
    vi.mocked(reviewStudyItem).mockResolvedValue(reviewed({ result: 'incorrect' }))
    const user = userEvent.setup()
    await startTyping(user)

    await user.type(screen.getByRole('textbox', { name: '英語で答える' }), "I'm sleepy")
    await user.click(screen.getByRole('button', { name: '答える' }))

    const status = await screen.findByRole('status')
    expect(status).toHaveTextContent('不正解')
    expect(status).toHaveTextContent("あなたの答え: I'm sleepy")
    expect(status).toHaveTextContent("正解: I'm tired.")
  })

  it('does not send an empty answer', async () => {
    const user = userEvent.setup()
    await startTyping(user)

    await user.click(screen.getByRole('button', { name: '答える' }))

    expect(reviewStudyItem).not.toHaveBeenCalled()
  })

  it('clears the answer box for the next question', async () => {
    vi.mocked(reviewStudyItem).mockResolvedValue(reviewed({ result: 'correct' }))
    const user = userEvent.setup()
    await startTyping(user)

    await user.type(screen.getByRole('textbox', { name: '英語で答える' }), "I'm tired{Enter}")
    await user.click(await screen.findByRole('button', { name: '次へ' }))

    expect(await screen.findByText('むかつく')).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: '英語で答える' })).toHaveValue('')
  })
})

describe('StudyPage pronunciations', () => {
  it('fills in missing pronunciations and look-alikes in the background', async () => {
    renderWithQuery(<StudyPage />)

    await screen.findByRole('button', { name: '学習を始める' })
    expect(fillPronunciations).toHaveBeenCalledTimes(1)
    expect(fillConfusables).toHaveBeenCalledTimes(1)
  })

  it('shows the pronunciation under an English prompt', async () => {
    const user = userEvent.setup()
    vi.mocked(startStudySession).mockResolvedValue([
      { ...quiz[0], quiz_type: 'en_to_ja', prompt: 'exhausted', ipa: 'ɪɡˈzɔːstɪd' },
    ])
    renderWithQuery(<StudyPage />)

    await user.click(await screen.findByRole('button', { name: '学習を始める' }))

    expect(await screen.findByLabelText('発音記号')).toHaveTextContent('/ɪɡˈzɔːstɪd/')
  })
})

describe('StudyPage answer chimes', () => {
  it('chimes the result of each answer', async () => {
    const user = userEvent.setup()
    vi.mocked(reviewStudyItem).mockResolvedValue(reviewed({ result: 'incorrect' }))
    renderWithQuery(<StudyPage />)
    await start(user)

    await user.click(screen.getByRole('button', { name: "I'm starving." }))

    await screen.findByText('不正解')
    expect(playResultSound).toHaveBeenCalledWith('incorrect')
  })
})
