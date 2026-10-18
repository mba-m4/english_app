import { useMutation } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { reviewStudyItem } from '../../api/study'
import type { QuizItem, ReviewResponse } from '../../types/study'
import { speak } from '../../lib/speech'
import { SpeakButton } from '../SpeakButton'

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

export function QuizRunner({
  items,
  listening = false,
  timeLimitSeconds,
  onFinish,
}: QuizRunnerProps) {
  const [index, setIndex] = useState(0)
  const [answers, setAnswers] = useState<AnsweredItem[]>([])
  const [selected, setSelected] = useState<string | null>()
  const [remaining, setRemaining] = useState(timeLimitSeconds ?? 0)
  const [timedOut, setTimedOut] = useState(false)
  const [typed, setTyped] = useState('')
  const shownAt = useRef(0)
  const item = items[index]
  const current = answers[index]
  const typing = item.quiz_type === 'ja_to_en_input'

  useEffect(() => {
    shownAt.current = Date.now()
  }, [index])

  useEffect(() => {
    if (listening) speak(items[index].prompt)
  }, [listening, items, index])

  const review = useMutation({
    mutationFn: (answer: string | null) =>
      reviewStudyItem(item.study_item_id, {
        quiz_type: item.quiz_type,
        selected_answer: answer,
        response_time_ms: Date.now() - shownAt.current,
      }),
    onSuccess: (result) => setAnswers((prev) => [...prev, { item, review: result }]),
  })

  const answer = (choice: string | null) => {
    if (current || review.isPending) return
    setSelected(choice)
    review.mutate(choice)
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
        mutate(null)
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
      setRemaining(timeLimitSeconds ?? 0)
      setTimedOut(false)
      setTyped('')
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
        <p className="text-xl font-semibold break-words">{item.prompt}</p>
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
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={next}
              className="rounded-md bg-emerald-700 px-5 py-2 font-medium text-white hover:bg-emerald-800"
            >
              {isLast ? '結果を見る' : '次へ'}
            </button>
            <SpeakButton
              text={item.quiz_type === 'en_to_ja' ? item.prompt : current.review.correct_answer}
            />
          </div>
        </div>
      ) : (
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
