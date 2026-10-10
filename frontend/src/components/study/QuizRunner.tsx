import { useMutation } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { reviewStudyItem } from '../../api/study'
import type { QuizItem, ReviewResponse } from '../../types/study'

export interface AnsweredItem {
  item: QuizItem
  review: ReviewResponse
}

interface QuizRunnerProps {
  items: QuizItem[]
  onFinish: (answers: AnsweredItem[]) => void
}

export function QuizRunner({ items, onFinish }: QuizRunnerProps) {
  const [index, setIndex] = useState(0)
  const [answers, setAnswers] = useState<AnsweredItem[]>([])
  const [selected, setSelected] = useState<string | null>()
  const shownAt = useRef(0)
  const item = items[index]
  const current = answers[index]

  useEffect(() => {
    shownAt.current = Date.now()
  }, [index])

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

  const isLast = index === items.length - 1
  const next = () => {
    if (isLast) {
      onFinish(answers)
    } else {
      setIndex(index + 1)
      setSelected(undefined)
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
      <p className="text-xl font-semibold break-words">{item.prompt}</p>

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
                : current.review.result === 'skip'
                  ? 'わからなかった'
                  : '不正解'}
            </p>
            {current.review.result !== 'correct' && (
              <p className="break-words">正解: {current.review.correct_answer}</p>
            )}
            <p className="text-sm">次は{current.review.interval_days}日後</p>
          </div>
          <button
            type="button"
            onClick={next}
            className="rounded-md bg-emerald-700 px-5 py-2 font-medium text-white hover:bg-emerald-800"
          >
            {isLast ? '結果を見る' : '次へ'}
          </button>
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
