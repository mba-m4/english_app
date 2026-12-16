import { useLayoutEffect, useRef } from 'react'
import { Link } from 'react-router'
import type { QuizItem } from '../../types/study'
import { SpeakButton } from '../SpeakButton'
import type { AnsweredItem } from './QuizRunner'

interface SessionSummaryProps {
  answers: AnsweredItem[]
  /** Where the list was scrolled to when a word was opened from it. */
  scrollTop?: number
  /** A word is about to be opened; the list is scrolled this far. */
  onOpenWord: (scrollTop: number) => void
  onBack: () => void
  /** Run another quiz with just these items. */
  onRetry: (items: QuizItem[]) => void
}

/** Opened from the results, the word page offers 「結果に戻る」. */
export const FROM_STUDY_SUMMARY = 'study-summary'

interface AnswerRowProps {
  answer: AnsweredItem
  missed: boolean
  onOpen: () => void
}

function AnswerRow({ answer, missed, onOpen }: AnswerRowProps) {
  const { vocab } = answer.review
  return (
    <li className="flex items-center gap-3 border-b border-line-soft py-3">
      <SpeakButton text={vocab.headword} />
      <Link
        to={`/vocab/${vocab.id}`}
        state={{ from: FROM_STUDY_SUMMARY }}
        onClick={onOpen}
        className="min-w-0 flex-1 hover:text-accent"
      >
        <span className="block font-serif text-base break-words">{vocab.headword}</span>
        <span className="block text-[13px] text-muted">
          {vocab.meanings.map((m) => m.meaning_ja).join('・')}
        </span>
      </Link>
      {missed && <span className="text-[11px] font-bold text-forgetting">要復習</span>}
    </li>
  )
}

export function SessionSummary({
  answers,
  scrollTop,
  onOpenWord,
  onBack,
  onRetry,
}: SessionSummaryProps) {
  const scroller = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    if (scroller.current && scrollTop) scroller.current.scrollTop = scrollTop
  }, [scrollTop])
  const open = () => onOpenWord(scroller.current?.scrollTop ?? 0)

  const correct = answers.filter((a) => a.review.result === 'correct')
  const misses = answers.filter((a) => a.review.result !== 'correct')

  return (
    <div ref={scroller} className="fixed inset-0 z-40 overflow-y-auto bg-white">
      <section className="flex flex-col items-center gap-1 bg-accent px-6 pt-12 pb-8 text-white">
        <p className="text-[15px]">{misses.length === 0 ? '全問正解！' : 'おつかれさま'}</p>
        <p className="text-6xl leading-tight font-bold tabular-nums">
          {correct.length}
          <span className="text-3xl opacity-80"> / {answers.length}</span>
        </p>
        <p className="text-sm opacity-90">
          {answers.length}問中 {correct.length}問正解
        </p>
      </section>

      <div className="mx-auto max-w-xl space-y-6 px-5 pt-6 pb-32">
        {misses.length > 0 && (
          <section className="space-y-1">
            <h3 className="text-[15px] font-bold">
              間違えた {misses.length}問
              <span className="ml-2 text-[13px] font-normal text-muted">明日もう一度出ます</span>
            </h3>
            <ul aria-label="間違えた問題">
              {misses.map((a) => (
                <AnswerRow key={a.item.study_item_id} answer={a} missed onOpen={open} />
              ))}
            </ul>
          </section>
        )}
        {correct.length > 0 && (
          <section className="space-y-1">
            <h3 className="text-[15px] font-bold">正解した {correct.length}問</h3>
            <ul aria-label="正解した問題">
              {correct.map((a) => (
                <AnswerRow key={a.item.study_item_id} answer={a} missed={false} onOpen={open} />
              ))}
            </ul>
          </section>
        )}
      </div>

      <div className="fixed inset-x-0 bottom-0 bg-white">
        <div className="mx-auto flex max-w-xl gap-2.5 px-5 pt-3 pb-8">
          {misses.length > 0 && (
            <button
              type="button"
              onClick={() => onRetry(misses.map((a) => a.item))}
              className="flex-1 rounded-full border border-ink py-3.5 text-[15px] font-bold hover:bg-line-soft"
            >
              間違えた{misses.length}問をもう一度
            </button>
          )}
          <button
            type="button"
            onClick={onBack}
            className="flex-1 rounded-full bg-ink py-3.5 text-[15px] font-bold text-white hover:bg-ink-soft"
          >
            終わる
          </button>
        </div>
      </div>
    </div>
  )
}
