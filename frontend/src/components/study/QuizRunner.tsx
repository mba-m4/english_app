import { useMutation } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { reviewStudyItem } from '../../api/study'
import type { QuizItem, ReviewResponse, SelfGrade } from '../../types/study'
import type { AutoExplanation } from '../../types/settings'
import { playResultSound } from '../../lib/sound'
import { recognizeEnglish, speak } from '../../lib/speech'
import { CheckIcon, CloseIcon } from '../icons'
import { Ipa } from '../Ipa'
import { AiExplanation } from './AiExplanation'
import { AnswerExplanation } from './AnswerExplanation'
import { ChoiceNotes } from './ChoiceNotes'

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
  /** When the AI explanation shows without its button (the setting). */
  autoExplanation?: AutoExplanation
  onFinish: (answers: AnsweredItem[]) => void
  /** ✕: stop early with whatever has been answered so far. */
  onQuit: (answers: AnsweredItem[]) => void
}

// Prompts in Japanese are shown large, with an example that blanks the answer.
// Flashcards show the English word on the front; the meaning is on the back.
const JAPANESE_PROMPTS = new Set(['ja_to_en', 'ja_to_en_input', 'speaking'])
// Choices that are English get the serif face.
const ENGLISH_CHOICES = new Set(['ja_to_en', 'cloze'])

function correctStreak(answers: AnsweredItem[]): number {
  let streak = 0
  for (let i = answers.length - 1; i >= 0 && answers[i].review.result === 'correct'; i--) {
    streak++
  }
  return streak
}

const SELF_GRADES: { grade: SelfGrade; label: string }[] = [
  { grade: 'again', label: 'もう一度' },
  { grade: 'hard', label: '難しい' },
  { grade: 'good', label: '覚えてた' },
  { grade: 'easy', label: '簡単' },
]

export function QuizRunner({
  items,
  listening = false,
  timeLimitSeconds: sessionTimeLimit,
  autoExplanation,
  onFinish,
  onQuit,
}: QuizRunnerProps) {
  const [index, setIndex] = useState(0)
  const [answers, setAnswers] = useState<AnsweredItem[]>([])
  const [selected, setSelected] = useState<string | null>()
  const [remaining, setRemaining] = useState(sessionTimeLimit ?? 0)
  const [timedOut, setTimedOut] = useState(false)
  const [typed, setTyped] = useState('')
  const shownAt = useRef(0)
  const item = items[index]
  const current = answers[index]
  const typing = item.quiz_type === 'ja_to_en_input'
  const flashcard = item.quiz_type === 'flashcard'
  const speaking = item.quiz_type === 'speaking'
  const [heard, setHeard] = useState<string>()
  const [flipped, setFlipped] = useState(false)
  // The "stop studying?" dialog; the timer waits while it is open.
  const [confirming, setConfirming] = useState(false)
  const pausedAt = useRef(0)
  // Flashcards are graded by the learner, so there is nothing to time out or skip.
  const timeLimitSeconds = flashcard ? null : sessionTimeLimit

  useEffect(() => {
    shownAt.current = Date.now()
  }, [index])

  // Why the last line wasn't heard, shown so it can be fixed (volume, site settings…).
  const [speechError, setSpeechError] = useState<string | null>(null)
  useEffect(() => {
    if (listening) speak(items[index].prompt, setSpeechError)
  }, [listening, items, index])

  const askToStop = () => {
    pausedAt.current = Date.now()
    setConfirming(true)
  }
  const keepGoing = () => {
    // The time spent on the dialog doesn't count against the question.
    shownAt.current += Date.now() - pausedAt.current
    setConfirming(false)
  }

  // The browser's back button asks too: an extra history entry catches it.
  useEffect(() => {
    if (!window.history.state?.studyGuard) {
      window.history.pushState({ ...window.history.state, studyGuard: true }, '')
    }
    const onBack = () => {
      window.history.pushState({ ...window.history.state, studyGuard: true }, '')
      askToStop()
    }
    window.addEventListener('popstate', onBack)
    return () => window.removeEventListener('popstate', onBack)
  }, [])

  const review = useMutation({
    mutationFn: (graded: { selected_answer: string | null } | { self_grade: SelfGrade }) =>
      reviewStudyItem(item.study_item_id, {
        quiz_type: item.quiz_type,
        ...graded,
        response_time_ms: Date.now() - shownAt.current,
      }),
    onSuccess: (result) => {
      playResultSound(result.result)
      setAnswers((prev) => [...prev, { item, review: result }])
    },
  })

  const listen = useMutation({
    mutationFn: () => recognizeEnglish(),
    onSuccess: (transcript) => {
      setHeard(transcript)
      answer(transcript)
    },
  })

  const answer = (choice: string | null) => {
    if (current || review.isPending) return
    setSelected(choice)
    review.mutate({ selected_answer: choice })
  }

  const waiting = !current && !review.isPending && !confirming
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
        mutate({ selected_answer: null })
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
      setRemaining(sessionTimeLimit ?? 0)
      setTimedOut(false)
      setTyped('')
      setFlipped(false)
      setHeard(undefined)
      setSpeechError(null)
      listen.reset()
      review.reset()
    }
  }

  const englishChoices = ENGLISH_CHOICES.has(item.quiz_type)
  const choiceClass = (choice: string) => {
    const base = `flex w-full items-center gap-2.5 rounded-2xl px-4 py-3.5 text-left text-[17px] break-words disabled:cursor-default ${
      englishChoices ? 'font-serif' : ''
    }`
    if (!current) return `${base} border border-line bg-white hover:border-accent`
    if (choice === current.review.correct_answer)
      return `${base} border-2 border-accent bg-accent-soft text-accent-strong`
    if (choice === selected) return `${base} border-2 border-forgetting bg-red-50 text-red-900`
    return `${base} border border-line-soft bg-white text-muted`
  }
  const streak = correctStreak(answers)

  return (
    <div className="fixed inset-0 z-40 overflow-y-auto bg-white">
      {confirming && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-ink/40 px-6">
          <div
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="stop-title"
            aria-describedby="stop-detail"
            className="w-full max-w-sm space-y-4 rounded-3xl bg-white p-6 text-center shadow-xl"
          >
            <h2 id="stop-title" className="text-lg font-bold">
              学習を中断しますか？
            </h2>
            <p id="stop-detail" className="text-sm text-muted">
              {answers.length > 0
                ? `ここまでの${answers.length}問の結果は保存されています。`
                : 'まだ1問も答えていません。'}
            </p>
            <div className="space-y-2">
              <button
                type="button"
                autoFocus
                onClick={keepGoing}
                className="w-full rounded-full bg-accent py-3 font-bold text-white hover:bg-accent-strong"
              >
                続ける
              </button>
              <button
                type="button"
                onClick={() => onQuit(answers)}
                className="w-full rounded-full py-3 text-sm text-muted hover:bg-line-soft hover:text-ink"
              >
                中断する
              </button>
            </div>
          </div>
        </div>
      )}
      <div className="mx-auto max-w-xl space-y-5 px-5 pt-4 pb-10">
        <header className="flex items-center gap-3">
          <button
            type="button"
            onClick={askToStop}
            aria-label="学習をやめる"
            className="-ml-2 flex size-11 items-center justify-center rounded-full text-ink hover:bg-line-soft"
          >
            <CloseIcon width={22} height={22} />
          </button>
          <div
            role="progressbar"
            aria-label="進み具合"
            aria-valuemin={0}
            aria-valuemax={items.length}
            aria-valuenow={answers.length}
            className="h-2 flex-1 overflow-hidden rounded-full bg-line-soft"
          >
            <div
              className="h-full rounded-full bg-accent transition-[width]"
              style={{ width: `${(answers.length / items.length) * 100}%` }}
            />
          </div>
          <p className="w-11 text-right text-sm text-muted tabular-nums">
            {index + 1} / {items.length}
          </p>
        </header>
        <div className="flex h-6 justify-center">
          {streak >= 2 && (
            <span className="rounded-full border border-learning/30 bg-amber-50 px-3 py-0.5 text-xs font-bold text-learning">
              {streak}問連続正解中
            </span>
          )}
        </div>
        {listening && !current ? (
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-muted">音声を聞いて、意味を選んでください</p>
            <button
              type="button"
              onClick={() => {
                setSpeechError(null)
                speak(item.prompt, setSpeechError)
              }}
              className="rounded-full border border-accent px-3 py-1.5 text-sm text-accent hover:bg-accent-soft"
            >
              もう一度聞く
            </button>
            {speechError && (
              <p
                role="alert"
                className="basis-full rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800"
              >
                音声を再生できませんでした（{speechError}）。
                {speechError === 'no-start'
                  ? '音量やミュート、ブラウザのサイト設定（音声）を確認して「もう一度聞く」を押してください。'
                  : speechError === 'not-allowed'
                    ? 'ブラウザが自動再生を止めました。「もう一度聞く」を押してください。'
                    : '「もう一度聞く」を押すか、別のブラウザで試してください。'}
              </p>
            )}
          </div>
        ) : JAPANESE_PROMPTS.has(item.quiz_type) ? (
          <div className="space-y-4 py-2 text-center">
            <p className="text-[28px] leading-snug font-bold tracking-wide break-words">
              {item.prompt}
            </p>
            {item.example && (
              <figure
                aria-label="例文"
                className="mx-auto max-w-md space-y-1 rounded-2xl bg-paper-dim px-4 py-3 text-left"
              >
                <p className="font-serif text-lg break-words">{item.example}</p>
                {item.example_translation && (
                  <figcaption className="text-sm text-muted">{item.example_translation}</figcaption>
                )}
              </figure>
            )}
          </div>
        ) : (
          <div className="space-y-2 py-2 text-center">
            <p className="font-serif text-2xl leading-snug break-words">{item.prompt}</p>
            {item.quiz_type !== 'cloze' && <Ipa ipa={item.ipa} className="block text-sm" />}
            {item.hint && <p className="text-sm text-muted">{item.hint}</p>}
          </div>
        )}

        {timeLimitSeconds !== null && !current && (
          <div className="space-y-1">
            <div
              role="progressbar"
              aria-label="残り時間"
              aria-valuemin={0}
              aria-valuemax={timeLimitSeconds}
              aria-valuenow={remaining}
              className="h-1.5 overflow-hidden rounded-full bg-line"
            >
              <div
                className={`h-full rounded-full transition-[width] duration-1000 ease-linear ${
                  remaining <= 1 ? 'bg-red-500' : 'bg-accent'
                }`}
                style={{ width: `${(remaining / timeLimitSeconds) * 100}%` }}
              />
            </div>
            <p className="text-right text-xs text-muted tabular-nums">残り {remaining}秒</p>
          </div>
        )}

        {flashcard &&
          (flipped ? (
            <div className="space-y-3">
              <p className="rounded-lg border border-accent-soft bg-accent-soft px-4 py-3 text-lg break-words">
                {item.answer}
              </p>
              {!current && (
                <div className="grid grid-cols-4 gap-2">
                  {SELF_GRADES.map(({ grade, label }) => (
                    <button
                      key={grade}
                      type="button"
                      disabled={review.isPending}
                      onClick={() => review.mutate({ self_grade: grade })}
                      className="rounded-lg border border-line bg-white px-2 py-2 text-sm hover:border-accent disabled:opacity-50"
                    >
                      {label}
                    </button>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <button
              type="button"
              onClick={() => setFlipped(true)}
              className="w-full rounded-lg border border-dashed border-line bg-white px-4 py-6 text-muted hover:border-accent"
            >
              答えを見る
            </button>
          ))}

        {speaking && (
          <div className="space-y-2">
            {!current && (
              <button
                type="button"
                disabled={listen.isPending || review.isPending}
                onClick={() => listen.mutate()}
                className="rounded-lg bg-accent px-5 py-3 font-medium text-white hover:bg-accent-strong disabled:opacity-50"
              >
                🎤 話す
              </button>
            )}
            {listen.isPending && <p className="text-sm text-muted">聞き取り中…</p>}
            {heard && <p className="break-words">聞き取った英語: {heard}</p>}
            {listen.error && (
              <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
                {listen.error.message}
              </p>
            )}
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
              className="min-w-0 flex-1 rounded-lg border border-line bg-white px-4 py-3 focus:border-accent focus:outline-none"
            />
            {!current && (
              <button
                type="submit"
                disabled={review.isPending}
                className="shrink-0 rounded-lg bg-accent px-4 py-3 font-medium text-white hover:bg-accent-strong disabled:opacity-50"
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
                {current && choice === current.review.correct_answer && (
                  <CheckIcon width={20} height={20} className="shrink-0" />
                )}
                {choice}
              </button>
            </li>
          ))}
        </ul>

        {review.error && (
          <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
            {review.error.message}
          </p>
        )}

        {current ? (
          <div className="space-y-4">
            <div role="status" className="space-y-1 border-t border-line pt-4">
              <p className="flex items-baseline gap-3">
                <span
                  className={`text-xl font-bold ${
                    current.review.result === 'correct' ? 'text-accent' : 'text-forgetting'
                  }`}
                >
                  {current.review.result === 'correct'
                    ? '正解！'
                    : timedOut
                      ? '時間切れ'
                      : current.review.result === 'skip'
                        ? 'わからなかった'
                        : '不正解'}
                </span>
                <span className="text-[13px] text-muted">
                  次は{current.review.interval_days}日後
                </span>
              </p>
              {typing && current.review.result === 'incorrect' && (
                <p className="text-sm break-words text-ink-soft">あなたの答え: {selected}</p>
              )}
              {current.review.result !== 'correct' && (
                <p className="text-sm break-words text-ink-soft">
                  正解: {current.review.correct_answer}
                </p>
              )}
            </div>
            <ChoiceNotes notes={item.choice_notes ?? {}} selected={selected} />
            <AiExplanation
              key={index}
              vocabId={item.vocab_id}
              result={current.review.result}
              auto={autoExplanation}
            />
            <AnswerExplanation review={current.review} />
            <div className="sticky bottom-0 -mx-5 bg-white px-5 pt-2 pb-6">
              <button
                type="button"
                onClick={next}
                className="w-full rounded-full bg-ink py-4 text-[17px] font-bold text-white hover:bg-ink-soft"
              >
                {isLast ? '結果を見る' : '次へ'}
              </button>
            </div>
          </div>
        ) : flashcard ? null : (
          <button
            type="button"
            disabled={review.isPending}
            onClick={() => answer(null)}
            className="mx-auto block rounded-full px-5 py-2.5 text-sm text-muted hover:bg-line-soft disabled:opacity-50"
          >
            わからない
          </button>
        )}
      </div>
    </div>
  )
}
