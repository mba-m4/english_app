import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { CATEGORY_LABELS, CRITERIA, formatBand, markPhrases } from '../../lib/diary'
import type {
  CriterionScore,
  DiaryCorrection,
  DiaryWord,
  IeltsCriterion,
  ModelNote,
} from '../../types/diary'
import { CefrBadge } from '../CefrBadge'
import { Ipa } from '../Ipa'
import { SpeakButton } from '../SpeakButton'

/** What Claude's grading of a piece of writing (a diary or an IELTS essay) holds. */
export interface Feedback {
  corrected_text: string
  model_text: string
  model_translation: string
  comment: string
  scores: Record<IeltsCriterion, CriterionScore>
  overall_band: number
  corrections: DiaryCorrection[]
  model_notes?: ModelNote[]
}

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="space-y-3">
      <h3 className="border-b border-line pb-1 text-lg font-bold">{title}</h3>
      {children}
    </section>
  )
}

/** The text with the given phrases struck out (what was wrong) or highlighted (the fix). */
interface MarkedProps {
  text: string
  phrases: string[]
  /** del: what was wrong; ins: what it became; mark: what the AI's version does better. */
  as: 'del' | 'ins' | 'mark'
}

function Marked({ text, phrases, as }: MarkedProps) {
  return (
    <p className="font-serif text-[17px] leading-relaxed whitespace-pre-wrap">
      {markPhrases(text, phrases).map((s, i) =>
        !s.marked ? (
          s.text
        ) : as === 'del' ? (
          <del key={i} className="text-red-700 decoration-red-400 decoration-2">
            {s.text}
          </del>
        ) : as === 'mark' ? (
          <mark key={i} className="rounded bg-amber-100 px-0.5 text-ink">
            {s.text}
          </mark>
        ) : (
          <ins
            key={i}
            className="rounded bg-accent-soft px-0.5 font-bold text-accent-strong no-underline"
          >
            {s.text}
          </ins>
        ),
      )}
    </p>
  )
}

function Scores({ feedback }: { feedback: Feedback }) {
  return (
    <section aria-label="IELTS 評価" className="space-y-3 rounded-2xl bg-line-soft p-3 sm:p-4">
      <div className="grid grid-cols-5 gap-1.5 text-center sm:gap-2">
        <div className="flex flex-col justify-center rounded-xl bg-accent-strong py-1.5 text-white">
          <span className="text-[10px] font-bold tracking-wide">Overall</span>
          <span className="text-2xl font-bold">{formatBand(feedback.overall_band)}</span>
        </div>
        {CRITERIA.map(({ key, short, ja }) => (
          <div key={key} className="flex flex-col justify-center rounded-xl bg-white py-1.5">
            <span className="text-[10px] font-bold text-muted">{short}</span>
            <span className="text-xl font-bold text-accent-strong">
              {feedback.scores[key].band}
            </span>
            <span className="truncate px-0.5 text-[10px] text-muted">{ja}</span>
          </div>
        ))}
      </div>
      {feedback.comment && (
        <p className="rounded-xl bg-white p-3 text-sm">
          <span className="mr-2 font-bold text-ink-soft">総評</span>
          {feedback.comment}
        </p>
      )}
      <details className="group">
        <summary className="cursor-pointer text-sm text-accent hover:underline">
          観点ごとの理由
        </summary>
        <ul className="mt-2 grid gap-2 sm:grid-cols-2">
          {CRITERIA.map(({ key, short, name, ja }) => {
            const score = feedback.scores[key]
            return (
              <li
                key={key}
                aria-label={`${name} ${score.band}`}
                className="flex gap-3 rounded-xl bg-white p-3"
              >
                <span className="w-6 shrink-0 text-center text-xl font-bold text-accent-strong">
                  {score.band}
                </span>
                <div className="min-w-0 space-y-0.5">
                  <p className="text-xs font-bold text-ink-soft">
                    {short}・{name}（{ja}）
                  </p>
                  {score.comment && <p className="text-sm">{score.comment}</p>}
                </div>
              </li>
            )
          })}
        </ul>
        <p className="mt-2 text-xs text-muted">
          IELTS Writing の4観点（0〜9）。Overall はその平均を0.5刻みにしたもの
        </p>
      </details>
    </section>
  )
}

function WordList({ label, words }: { label: string; words: DiaryWord[] }) {
  if (words.length === 0) return null
  return (
    <div className="space-y-2">
      <h4 className="text-sm font-bold text-ink-soft">{label}</h4>
      <ul aria-label={label} className="divide-y divide-line rounded-2xl border border-line">
        {words.map((w) => (
          <li key={w.vocab_id}>
            <Link
              to={`/vocab/${w.vocab_id}`}
              className="flex items-center gap-3 px-4 py-2.5 hover:bg-line-soft"
            >
              <div className="min-w-0 flex-1">
                <p className="flex flex-wrap items-baseline gap-x-2">
                  <span className="font-serif text-lg font-bold">{w.headword}</span>
                  <Ipa ipa={w.ipa} className="text-sm" />
                </p>
                <p className="text-sm text-ink-soft">{w.meaning_ja}</p>
              </div>
              <CefrBadge cefr={w.cefr} />
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}

interface WritingFeedbackProps {
  /** Heading for what was written, e.g. 日記 or エッセイ. */
  originalTitle: string
  original: string
  feedback: Feedback
  words: DiaryWord[]
}

/** Bands, the writing with its mistakes, the correction, the AI's version and the words. */
export function WritingFeedback({
  originalTitle,
  original,
  feedback,
  words,
}: WritingFeedbackProps) {
  return (
    <>
      <Scores feedback={feedback} />

      <Section title={originalTitle}>
        <Marked text={original} phrases={feedback.corrections.map((c) => c.original)} as="del" />
      </Section>

      <Section title="添削">
        <Marked
          text={feedback.corrected_text}
          phrases={feedback.corrections.map((c) => c.corrected)}
          as="ins"
        />
        {feedback.corrections.length > 0 && (
          <ul className="space-y-2">
            {feedback.corrections.map((c) => (
              <li key={c.id} className="space-y-1 rounded-xl border border-line p-3">
                <p className="flex flex-wrap items-center gap-2">
                  <span className="font-serif text-red-700 line-through decoration-red-400">
                    {c.original}
                  </span>
                  <span aria-hidden className="text-muted">
                    →
                  </span>
                  <span className="font-serif font-bold text-accent-strong">{c.corrected}</span>
                  <span className="rounded-full bg-line-soft px-2 py-0.5 text-[11px] text-muted">
                    {CATEGORY_LABELS[c.category]}
                  </span>
                </p>
                <p className="text-sm text-ink-soft">{c.explanation}</p>
                {c.lesson && (
                  <Link
                    to={`/lessons/${c.lesson.id}`}
                    className="inline-block text-xs text-accent hover:underline"
                  >
                    → {c.lesson.label} {c.lesson.title}
                  </Link>
                )}
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title="AIが書くなら">
        <div className="flex items-start gap-2">
          <SpeakButton text={feedback.model_text} />
          <div className="min-w-0 flex-1 space-y-2">
            <Marked
              text={feedback.model_text}
              phrases={(feedback.model_notes ?? []).map((n) => n.model)}
              as="mark"
            />
            {feedback.model_translation && (
              <p className="text-sm whitespace-pre-wrap text-muted">{feedback.model_translation}</p>
            )}
          </div>
        </div>
        {feedback.model_notes && feedback.model_notes.length > 0 && (
          <div className="space-y-2">
            <h4 id="model-notes" className="text-sm font-bold text-ink-soft">
              添削版との違い
            </h4>
            <ul aria-labelledby="model-notes" className="space-y-2">
              {feedback.model_notes.map((n) => (
                <li key={n.id} className="space-y-1 rounded-xl border border-line p-3">
                  <p className="flex flex-wrap items-center gap-2">
                    {n.corrected ? (
                      <>
                        <span className="font-serif text-ink-soft">{n.corrected}</span>
                        <span aria-hidden className="text-muted">
                          →
                        </span>
                      </>
                    ) : (
                      <span className="rounded-full bg-line-soft px-2 py-0.5 text-[11px] text-muted">
                        追加
                      </span>
                    )}
                    <span className="rounded bg-amber-100 px-0.5 font-serif font-bold">
                      {n.model}
                    </span>
                  </p>
                  <p className="text-sm text-ink-soft">{n.explanation}</p>
                </li>
              ))}
            </ul>
          </div>
        )}
      </Section>

      <Section title="単語">
        {words.length === 0 ? (
          <p className="text-sm text-muted">単語はありません。</p>
        ) : (
          <div className="space-y-4">
            <WordList label="使った単語" words={words.filter((w) => w.role === 'used')} />
            <WordList label="覚えたい表現" words={words.filter((w) => w.role === 'suggested')} />
          </div>
        )}
      </Section>
    </>
  )
}
