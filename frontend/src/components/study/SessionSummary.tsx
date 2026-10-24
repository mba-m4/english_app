import { Link } from 'react-router'
import type { AnsweredItem } from './QuizRunner'

interface SessionSummaryProps {
  answers: AnsweredItem[]
  onBack: () => void
}

export function SessionSummary({ answers, onBack }: SessionSummaryProps) {
  const correct = answers.filter((a) => a.review.result === 'correct').length
  const misses = answers.filter((a) => a.review.result !== 'correct')

  return (
    <div className="space-y-5">
      <p className="text-xl font-semibold tabular-nums">
        {answers.length}問中 {correct}問正解
      </p>

      {misses.length > 0 && (
        <section className="space-y-2">
          <h3 className="text-sm font-medium text-ink-soft">間違えた問題</h3>
          <ul aria-label="間違えた問題" className="space-y-2">
            {misses.map(({ item, review }) => (
              <li
                key={item.study_item_id}
                className="rounded-lg border border-line bg-white px-4 py-3"
              >
                <Link
                  to={`/entries/${item.entry_id}`}
                  className="block break-words hover:text-accent hover:underline"
                >
                  {item.prompt}
                </Link>
                <p className="text-sm break-words text-accent">{review.correct_answer}</p>
              </li>
            ))}
          </ul>
        </section>
      )}

      <button
        type="button"
        onClick={onBack}
        className="rounded-md bg-accent px-5 py-2 font-medium text-white hover:bg-accent-strong"
      >
        学習ホームに戻る
      </button>
    </div>
  )
}
