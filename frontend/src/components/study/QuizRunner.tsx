import { useMutation } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { reviewStudyItem } from '../../api/study'
import type { QuizItem, ReviewResponse, SelfGrade } from '../../types/study'
import { recognizeEnglish, speak } from '../../lib/speech'
import { AnswerExplanation } from './AnswerExplanation'

export interface AnsweredItem {
  item: QuizItem
  review: ReviewResponse
}

interface QuizRunnerProps {
  items: QuizItem[]
  /** Play the English prompt instead of showing it until the question is answered. */
  listening?: boolean
  /** Seconds per question; null means unlimited. */
  timeLimitSeconds: number | null
  onFinish: (answers: AnsweredItem[]) => void
}

const SELF_GRADES: { grade: SelfGrade; label: string }[] = [
  { grade: 'again', label: 'もう一度' },
  { grade: 'hard', label: '難しい' },
  { grade: 'good', label: '覚えてた' },
  { grade: 'easy', label: '簡単' },
]

export function QuizRunner({
  items,
  listening = false,
  timeLimitSeconds: sessionTimeLimit,
  onFinish,
}: QuizRunnerProps) {
  const [index, setIndex] = useState(0)
  const [answers, setAnswers] = useState<AnsweredItem[]>([])
  const [selected, setSelected] = useState<string | null>()
  const [remaining, setRemaining] = useState(sessionTimeLimit ?? 0)
  const [timedOut, setTimedOut] = useState(false)
  const [typed, setTyped] = useState('')
  const shownAt = useRef(0)
  const item = items[index]
  const current = answers[index]
  const typing = item.quiz_type === 'ja_to_en_input'
  const flashcard = item.quiz_type === 'flashcard'
  const speaking = item.quiz_type === 'speaking'
  const [heard, setHeard] = useState<string>()
  const [flipped, setFlipped] = useState(false)
  // Flashcards are graded by the learner, so there is nothing to time out or skip.
  const timeLimitSeconds = flashcard ? null : sessionTimeLimit

  useEffect(() => {
    shownAt.current = Date.now()
  }, [index])

  useEffect(() => {
    if (listening) speak(items[index].prompt)
  }, [listening, items, index])

  const review = useMutation({
    mutationFn: (graded: { selected_answer: string | null } | { self_grade: SelfGrade }) =>
      reviewStudyItem(item.study_item_id, {
        quiz_type: item.quiz_type,
        ...graded,
        response_time_ms: Date.now() - shownAt.current,
      }),
    onSuccess: (result) => setAnswers((prev) => [...prev, { item, review: result }]),
  })

  const listen = useMutation({
    mutationFn: () => recognizeEnglish(),
    onSuccess: (transcript) => {
      setHeard(transcript)
      answer(transcript)
    },
  })

  const answer = (choice: string | null) => {
    if (current || review.isPending) return
    setSelected(choice)
    review.mutate({ selected_answer: choice })
  }

  const waiting = !current && !review.isPending
  const { mutate } = review
  useEffect(() => {
    if (!timeLimitSeconds || !waiting) return
    const timer = setInterval(() => {
      const left = timeLimitSeconds - Math.floor((Date.now() - shownAt.current) / 1000)
      setRemaining(Math.max(left, 0))
      if (left <= 0) {
        clearInterval(timer)
        setTimedOut(true)
        setSelected(null)
        mutate({ selected_answer: null })
      }
    }, 1000)
    return () => clearInterval(timer)
  }, [timeLimitSeconds, waiting, index, mutate])

  const isLast = index === items.length - 1
  const next = () => {
    if (isLast) {
      onFinish(answers)
    } else {
      setIndex(index + 1)
      setSelected(undefined)
      setRemaining(sessionTimeLimit ?? 0)
      setTimedOut(false)
      setTyped('')
      setFlipped(false)
      setHeard(undefined)
      listen.reset()
      review.reset()
    }
  }

  const choiceClass = (choice: string) => {
    const base = 'w-full rounded-lg border px-4 py-3 text-left break-words disabled:cursor-default'
    if (!current) return `${base} border-stone-300 bg-white hover:border-emerald-600`
    if (choice === current.review.correct_answer)
      return `${base} border-emerald-700 bg-emerald-50 text-emerald-900`
    if (choice === selected) return `${base} border-red-600 bg-red-50 text-red-900`
    return `${base} border-stone-200 bg-white text-stone-400`
  }

  return (
    <div className="space-y-4">
      <p className="text-sm text-stone-500 tabular-nums">
        {index + 1} / {items.length}
      </p>
      {listening && !current ? (
        <div className="flex items-center gap-3">
          <p className="text-stone-600">音声を聞いて、意味を選んでください</p>
          <button
            type="button"
            onClick={() => speak(item.prompt)}
            className="rounded-md border border-emerald-700 px-3 py-1.5 text-sm text-emerald-800 hover:bg-emerald-50"
          >
            もう一度聞く
          </button>
        </div>
      ) : (
        <div className="space-y-1">
          <p className="text-xl font-semibold break-words">{item.prompt}</p>
          {item.hint && <p className="text-sm text-stone-500">{item.hint}</p>}
        </div>
      )}

      {timeLimitSeconds !== null && !current && (
        <div className="space-y-1">
          <div
            role="progressbar"
            aria-label="残り時間"
            aria-valuemin={0}
            aria-valuemax={timeLimitSeconds}
            aria-valuenow={remaining}
            className="h-1.5 overflow-hidden rounded-full bg-stone-200"
          >
            <div
              className={`h-full rounded-full transition-[width] duration-1000 ease-linear ${
                remaining <= 1 ? 'bg-red-500' : 'bg-emerald-600'
              }`}
              style={{ width: `${(remaining / timeLimitSeconds) * 100}%` }}
            />
          </div>
          <p className="text-right text-xs text-stone-500 tabular-nums">残り {remaining}秒</p>
        </div>
      )}

      {flashcard &&
        (flipped ? (
          <div className="space-y-3">
            <p className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-lg break-words">
              {item.answer}
            </p>
            {!current && (
              <div className="grid grid-cols-4 gap-2">
                {SELF_GRADES.map(({ grade, label }) => (
                  <button
                    key={grade}
                    type="button"
                    disabled={review.isPending}
                    onClick={() => review.mutate({ self_grade: grade })}
                    className="rounded-lg border border-stone-300 bg-white px-2 py-2 text-sm hover:border-emerald-600 disabled:opacity-50"
                  >
                    {label}
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          <button
            type="button"
            onClick={() => setFlipped(true)}
            className="w-full rounded-lg border border-dashed border-stone-300 bg-white px-4 py-6 text-stone-600 hover:border-emerald-600"
          >
            答えを見る
          </button>
        ))}

      {speaking && (
        <div className="space-y-2">
          {!current && (
            <button
              type="button"
              disabled={listen.isPending || review.isPending}
              onClick={() => listen.mutate()}
              className="rounded-lg bg-emerald-700 px-5 py-3 font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
            >
              🎤 話す
            </button>
          )}
          {listen.isPending && <p className="text-sm text-stone-500">聞き取り中…</p>}
          {heard && <p className="break-words">聞き取った英語: {heard}</p>}
          {listen.error && (
            <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
              {listen.error.message}
            </p>
          )}
        </div>
      )}

      {typing && (
        <form
          onSubmit={(e) => {
            e.preventDefault()
            if (typed.trim()) answer(typed.trim())
          }}
          className="flex gap-2"
        >
          <input
            key={index}
            aria-label="英語で答える"
            autoFocus
            autoComplete="off"
            autoCapitalize="off"
            spellCheck={false}
            value={typed}
            readOnly={Boolean(current) || review.isPending}
            onChange={(e) => setTyped(e.target.value)}
            className="min-w-0 flex-1 rounded-lg border border-stone-300 bg-white px-4 py-3 focus:border-emerald-600 focus:outline-none"
          />
          {!current && (
            <button
              type="submit"
              disabled={review.isPending}
              className="shrink-0 rounded-lg bg-emerald-700 px-4 py-3 font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
            >
              答える
            </button>
          )}
        </form>
      )}

      <ul className="space-y-2">
        {item.choices.map((choice) => (
          <li key={choice}>
            <button
              type="button"
              disabled={Boolean(current) || review.isPending}
              onClick={() => answer(choice)}
              className={choiceClass(choice)}
            >
              {choice}
            </button>
          </li>
        ))}
      </ul>

      {review.error && (
        <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
          {review.error.message}
        </p>
      )}

      {current ? (
        <div className="space-y-3">
          <div
            role="status"
            className={
              current.review.result === 'correct'
                ? 'rounded-md bg-emerald-50 px-3 py-2 text-emerald-900'
                : 'rounded-md bg-red-50 px-3 py-2 text-red-900'
            }
          >
            <p className="font-medium">
              {current.review.result === 'correct'
                ? '正解！'
                : timedOut
                  ? '時間切れ'
                  : current.review.result === 'skip'
                    ? 'わからなかった'
                    : '不正解'}
            </p>
            {typing && current.review.result === 'incorrect' && (
              <p className="break-words">あなたの答え: {selected}</p>
            )}
            {current.review.result !== 'correct' && (
              <p className="break-words">正解: {current.review.correct_answer}</p>
            )}
            <p className="text-sm">次は{current.review.interval_days}日後</p>
          </div>
          <AnswerExplanation review={current.review} />
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={next}
              className="rounded-md bg-emerald-700 px-5 py-2 font-medium text-white hover:bg-emerald-800"
            >
              {isLast ? '結果を見る' : '次へ'}
            </button>
          </div>
        </div>
      ) : flashcard ? null : (
        <button
          type="button"
          disabled={review.isPending}
          onClick={() => answer(null)}
          className="rounded-md px-4 py-2 text-sm text-stone-600 hover:bg-stone-100 disabled:opacity-50"
        >
          わからない
        </button>
      )}
    </div>
  )
}
