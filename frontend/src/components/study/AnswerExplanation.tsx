import type { ReviewResponse } from '../../types/study'
import { SpeakButton } from '../SpeakButton'

interface AnswerExplanationProps {
  review: ReviewResponse
}

/** Shown under each answered question: the word, its meanings, the sentences it came up in
 * while chatting and the phrases it was looked up in, all in place so the session goes on. */
export function AnswerExplanation({ review }: AnswerExplanationProps) {
  const { vocab } = review

  return (
    <section aria-label="解説" className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-serif text-2xl break-words">{vocab.headword}</span>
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

      {vocab.contexts.length > 0 && (
        <div className="space-y-2">
          <h4 className="text-xs font-bold text-muted">会話で出てきた文</h4>
          <ul aria-label="会話で出てきた文" className="space-y-2">
            {vocab.contexts.map((c) => (
              <li key={c.english_sentence} className="flex items-start gap-2">
                <SpeakButton text={c.english_sentence} />
                <div className="min-w-0 flex-1 border-l-2 border-accent-soft pl-2 text-sm">
                  <p className="font-serif italic">{c.english_sentence}</p>
                  <p className="text-xs text-muted">{c.japanese_translation}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}

      {vocab.occurrences.length > 0 && (
        <div className="space-y-2">
          <h4 className="text-xs font-bold text-muted">調べたフレーズ</h4>
          <ul aria-label="調べたフレーズ" className="space-y-2">
            {vocab.occurrences.map((o) => (
              <li key={o.expression_id} className="flex items-start gap-2">
                <SpeakButton text={o.english_text} />
                <div className="min-w-0 flex-1">
                  <p className="font-serif text-[15px]">{o.english_text}</p>
                  <p className="text-xs text-muted">{o.japanese_text}</p>
                  {o.examples.map((e) => (
                    <p
                      key={e.english_sentence}
                      className="mt-1 border-l-2 border-accent-soft pl-2 text-sm"
                    >
                      <span className="block font-serif italic">{e.english_sentence}</span>
                      <span className="block text-xs text-muted">{e.japanese_translation}</span>
                    </p>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}
