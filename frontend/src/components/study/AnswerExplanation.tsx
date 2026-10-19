import { Link } from 'react-router'
import type { ReviewResponse } from '../../types/study'
import { SpeakButton } from '../SpeakButton'

interface AnswerExplanationProps {
  review: ReviewResponse
}

/** Shown under each answered question: the phrase pair, its nuance and example sentences. */
export function AnswerExplanation({ review }: AnswerExplanationProps) {
  const { expression } = review

  return (
    <section
      aria-label="解説"
      className="space-y-3 rounded-lg border border-stone-200 bg-white p-4"
    >
      <div className="space-y-1">
        <p className="text-sm text-stone-600">{review.japanese_text}</p>
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-lg font-medium break-words">{expression.english_text}</span>
          <SpeakButton text={expression.english_text} />
          <span className="rounded bg-stone-100 px-2 py-0.5 text-xs text-stone-700">
            {expression.formality}
          </span>
        </div>
      </div>

      {expression.nuance && <p className="text-sm text-stone-700">{expression.nuance}</p>}

      {expression.example_sentences.length > 0 && (
        <div className="space-y-2">
          <h4 className="text-xs font-medium text-stone-500">例文</h4>
          {expression.example_sentences.map((example) => (
            <div
              key={example.id}
              className="flex items-start gap-2 border-l-2 border-emerald-200 pl-3 text-sm"
            >
              <div className="min-w-0 flex-1">
                <p>{example.english_sentence}</p>
                <p className="text-stone-500">{example.japanese_translation}</p>
              </div>
              <SpeakButton text={example.english_sentence} />
            </div>
          ))}
        </div>
      )}

      <Link
        to={`/entries/${review.entry_id}`}
        className="inline-block text-sm text-emerald-800 hover:underline"
      >
        詳細を見る
      </Link>
    </section>
  )
}
