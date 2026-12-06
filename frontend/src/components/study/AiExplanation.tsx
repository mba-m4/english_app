import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { explainStudyItem } from '../../api/study'
import type { QuizItem, ReviewResult } from '../../types/study'

interface AiExplanationProps {
  item: QuizItem
  /** What the learner picked, typed or said; null when they gave up or ran out of time. */
  selected: string | null | undefined
  result: ReviewResult
}

/** The sentence shown with the question, so the AI explains the same thing the learner saw. */
function hintOf(item: QuizItem): string | null {
  if (item.hint) return item.hint
  if (!item.example) return null
  return item.example_translation ? `${item.example}（${item.example_translation}）` : item.example
}

const heading = 'text-xs font-bold tracking-wide text-muted'

/** A teacher-style AI explanation: shown at once after a miss, on request after a hit. */
export function AiExplanation({ item, selected, result }: AiExplanationProps) {
  const [asked, setAsked] = useState(result !== 'correct')
  const selectedAnswer = selected ?? null
  const query = useQuery({
    queryKey: ['explanation', item.study_item_id, item.quiz_type, item.prompt, selectedAnswer],
    queryFn: () =>
      explainStudyItem(item.study_item_id, {
        quiz_type: item.quiz_type,
        prompt: item.prompt,
        hint: hintOf(item),
        choices: item.choices,
        selected_answer: selectedAnswer,
      }),
    enabled: asked,
    staleTime: Infinity,
  })

  if (!asked) {
    return (
      <button
        type="button"
        onClick={() => setAsked(true)}
        className="w-full rounded-2xl border border-accent/40 px-4 py-3 text-sm font-bold text-accent-strong hover:bg-accent-soft"
      >
        AIの解説を見る
      </button>
    )
  }
  if (query.isPending) {
    return (
      <p role="status" className="rounded-2xl bg-paper-dim px-4 py-3 text-sm text-muted">
        AIが解説を書いています…
      </p>
    )
  }
  if (query.isError) {
    return (
      <div role="alert" className="space-y-2 rounded-2xl bg-red-50 px-4 py-3 text-sm text-red-800">
        <p>AIの解説を取得できませんでした（{query.error.message}）</p>
        <button
          type="button"
          onClick={() => query.refetch()}
          className="rounded-full border border-red-300 px-3 py-1 hover:bg-red-100"
        >
          もう一度
        </button>
      </div>
    )
  }

  const { point, grammar, why_not: whyNot, word_notes: wordNotes, related } = query.data
  return (
    <section
      aria-label="AIの解説"
      className="space-y-4 rounded-2xl border border-accent/30 bg-accent-soft/40 px-4 py-4"
    >
      <div className="space-y-1">
        <h3 className="text-sm font-bold text-accent-strong">AIの解説</h3>
        <p className="font-bold break-words">{point}</p>
      </div>
      {grammar && (
        <div className="space-y-1">
          <h4 className={heading}>文の形から考える</h4>
          <p className="break-words">{grammar}</p>
        </div>
      )}
      {whyNot.length > 0 && (
        <div className="space-y-1">
          <h4 className={heading}>ほかの選択肢</h4>
          <ul aria-label="ほかの選択肢" className="space-y-2">
            {whyNot.map(({ choice, reason }) => (
              <li key={choice} className="break-words">
                <span className="font-serif font-bold">{choice}</span>
                {choice === selectedAnswer && (
                  <span className="ml-2 rounded-full bg-red-100 px-2 py-0.5 text-[11px] font-bold text-red-800">
                    あなたの答え
                  </span>
                )}
                <p className="text-sm text-ink-soft">{reason}</p>
              </li>
            ))}
          </ul>
        </div>
      )}
      {wordNotes && (
        <div className="space-y-1">
          <h4 className={heading}>この語について</h4>
          <p className="break-words">{wordNotes}</p>
        </div>
      )}
      {related.length > 0 && (
        <div className="space-y-1">
          <h4 className={heading}>似た表現・言い換え</h4>
          <ul className="space-y-1">
            {related.map(({ expression, note }) => (
              <li key={expression} className="break-words">
                <span className="font-serif font-bold">{expression}</span>
                <span className="text-sm text-ink-soft"> — {note}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}
