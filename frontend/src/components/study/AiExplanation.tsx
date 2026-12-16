import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { explainVocab } from '../../api/vocab'
import type { AutoExplanation } from '../../types/settings'
import type { ReviewResult } from '../../types/study'
import type { WordExplanation } from '../../types/vocab'

interface AiExplanationProps {
  vocabId: number
  result: ReviewResult
  /** When to show it without the button (the setting): default after a miss. */
  auto?: AutoExplanation
}

const heading = 'text-xs font-bold tracking-wide text-muted'

/** The AI's explanation of the word: by default shown at once after a miss and on request
 * after a hit; the setting can make it always or only on request.
 * It is made once per word and kept, so showing it again costs nothing. */
export function AiExplanation({ vocabId, result, auto = 'missed' }: AiExplanationProps) {
  const [asked, setAsked] = useState(
    auto === 'always' || (auto === 'missed' && result !== 'correct'),
  )
  const query = useQuery({
    queryKey: ['word-explanation', vocabId],
    queryFn: () => explainVocab(vocabId),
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

  return <ExplanationCard explanation={query.data} />
}

/** A saved explanation: the point, usage, look-alikes and related expressions. */
export function ExplanationCard({ explanation }: { explanation: WordExplanation }) {
  const { point, usage, look_alikes: lookAlikes, related } = explanation
  return (
    <section
      aria-label="AIの解説"
      className="space-y-4 rounded-2xl border border-accent/30 bg-accent-soft/40 px-4 py-4"
    >
      <div className="space-y-1">
        <h3 className="text-sm font-bold text-accent-strong">AIの解説</h3>
        <p className="font-bold break-words">{point}</p>
      </div>
      {usage && (
        <div className="space-y-1">
          <h4 className={heading}>使い方</h4>
          <p className="break-words">{usage}</p>
        </div>
      )}
      {lookAlikes.length > 0 && (
        <div className="space-y-1">
          <h4 className={heading}>紛らわしい語との見分け方</h4>
          <ul className="space-y-2">
            {lookAlikes.map(({ word, note }) => (
              <li key={word} className="break-words">
                <span className="font-serif font-bold">{word}</span>
                <p className="text-sm text-ink-soft">{note}</p>
              </li>
            ))}
          </ul>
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
