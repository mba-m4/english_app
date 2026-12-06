import type { ReviewResponse } from '../../types/study'
import { ExampleList } from '../ExampleList'
import { Ipa } from '../Ipa'
import { SpeakButton } from '../SpeakButton'

interface AnswerExplanationProps {
  review: ReviewResponse
}

/** Shown under each answered question: the word, its meanings and its example sentences,
 * all in place (no links away) so the session goes on. */
export function AnswerExplanation({ review }: AnswerExplanationProps) {
  const { vocab } = review

  return (
    <section aria-label="解説" className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-serif text-2xl break-words">{vocab.headword}</span>
        <Ipa ipa={vocab.ipa} />
        <SpeakButton text={vocab.headword} />
        {vocab.cefr && (
          <span className="ml-auto rounded-full bg-accent-soft px-2 py-0.5 text-[11px] font-bold text-accent-strong">
            {vocab.cefr}
          </span>
        )}
      </div>

      <ul className="space-y-0.5">
        {vocab.meanings.map((m) => (
          <li key={m.id} className="flex items-baseline gap-2">
            {m.part_of_speech && <span className="text-xs text-muted">{m.part_of_speech}</span>}
            <span>{m.meaning_ja}</span>
          </li>
        ))}
      </ul>

      <ExampleList vocab={vocab} limit={3} links={false} heading="h4" />
    </section>
  )
}
