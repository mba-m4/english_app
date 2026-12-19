import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { answerExercise } from '../../api/curriculum'
import type { AttemptResult, DueExercise, Exercise, ExerciseKind } from '../../types/curriculum'
import { ErrorAlert } from '../TileGrid'

const KIND_LABELS: Record<ExerciseKind, string> = {
  choice: '選択',
  fill: '穴埋め',
  correct: '誤文訂正',
  reorder: '並べ替え',
  transform: '書き換え',
}

const INSTRUCTIONS: Record<ExerciseKind, string> = {
  choice: '空欄に入るものを選んでください',
  fill: '空欄に入る語を書いてください',
  correct: '間違いを直して、文全体を書いてください',
  reorder: '語句をタップして、日本語に合う英文にしてください',
  transform: '指示どおりに書き換えてください',
}

function shuffled<T>(items: T[]): T[] {
  const copy = [...items]
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[copy[i], copy[j]] = [copy[j], copy[i]]
  }
  return copy
}

const chipBase = 'rounded-xl border px-3 py-2 font-serif text-[16px] hover:border-accent'
const chip = `${chipBase} border-line bg-white`

/** Pieces to tap into a sentence; tapping a placed piece puts it back. */
function Reorder({
  pieces,
  disabled,
  onAnswer,
}: {
  pieces: string[]
  disabled: boolean
  onAnswer: (answer: string) => void
}) {
  // Indexes into the shuffled pieces, so the same word twice stays two pieces.
  const [order] = useState(() => shuffled(pieces.map((_, i) => i)))
  const [placed, setPlaced] = useState<number[]>([])
  const pool = order.filter((i) => !placed.includes(i))

  return (
    <div className="space-y-4">
      <div
        role="group"
        aria-label="並べた文"
        className="flex min-h-14 flex-wrap gap-2 rounded-2xl border-2 border-dashed border-line p-2"
      >
        {placed.map((i) => (
          <button
            key={i}
            type="button"
            disabled={disabled}
            onClick={() => setPlaced(placed.filter((p) => p !== i))}
            className={`${chipBase} border-accent bg-accent-soft`}
          >
            {pieces[i]}
          </button>
        ))}
      </div>
      <div role="group" aria-label="語句" className="flex flex-wrap gap-2">
        {pool.map((i) => (
          <button
            key={i}
            type="button"
            disabled={disabled}
            onClick={() => setPlaced([...placed, i])}
            className={chip}
          >
            {pieces[i]}
          </button>
        ))}
      </div>
      <button
        type="button"
        disabled={disabled || pool.length > 0}
        onClick={() => onAnswer(placed.map((i) => pieces[i]).join(' '))}
        className="w-full rounded-full bg-ink py-3.5 font-bold text-white disabled:opacity-40"
      >
        答える
      </button>
    </div>
  )
}

/** Typed answers: a blank, a rewrite, or the wrong sentence to fix in place. */
function Typed({
  exercise,
  disabled,
  onAnswer,
}: {
  exercise: Exercise
  disabled: boolean
  onAnswer: (answer: string) => void
}) {
  const [text, setText] = useState(exercise.kind === 'correct' ? exercise.prompt : '')
  const short = exercise.kind === 'fill'
  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault()
        if (text.trim()) onAnswer(text)
      }}
    >
      {short ? (
        <input
          aria-label="答え"
          value={text}
          disabled={disabled}
          autoCapitalize="off"
          autoCorrect="off"
          spellCheck={false}
          onChange={(e) => setText(e.target.value)}
          className="w-full rounded-2xl border border-line px-4 py-3 font-serif text-[17px] focus:border-accent focus:outline-none"
        />
      ) : (
        <textarea
          aria-label="答え"
          value={text}
          disabled={disabled}
          rows={3}
          autoCorrect="off"
          spellCheck={false}
          onChange={(e) => setText(e.target.value)}
          className="w-full rounded-2xl border border-line px-4 py-3 font-serif text-[17px] focus:border-accent focus:outline-none"
        />
      )}
      <button
        type="submit"
        disabled={disabled || !text.trim()}
        className="w-full rounded-full bg-ink py-3.5 font-bold text-white disabled:opacity-40"
      >
        答える
      </button>
    </form>
  )
}

interface Answered {
  exercise: Exercise
  result: AttemptResult
}

function Summary({
  answered,
  doneLink,
}: {
  answered: Answered[]
  doneLink: { to: string; label: string }
}) {
  const misses = answered.filter((a) => !a.result.correct)
  return (
    <div className="space-y-6">
      <div className="rounded-2xl bg-accent p-6 text-center text-white">
        <p className="text-5xl font-bold tabular-nums">
          {answered.length - misses.length}
          <span className="text-2xl opacity-80"> / {answered.length}</span>
        </p>
        <p className="mt-1 text-sm">
          {answered.length}問中 {answered.length - misses.length}問正解
        </p>
      </div>
      {misses.length > 0 && (
        <section className="space-y-2">
          <h3 className="font-bold">
            間違えた {misses.length}問
            <span className="ml-2 text-sm font-normal text-muted">明日もう一度出ます</span>
          </h3>
          <ul aria-label="間違えた問題" className="space-y-2">
            {misses.map(({ exercise, result }) => (
              <li key={exercise.id} className="space-y-1 rounded-xl border border-line p-3">
                <p className="font-serif">{exercise.prompt}</p>
                <p className="font-serif font-bold text-accent-strong">→ {result.answers[0]}</p>
                {result.explanation && (
                  <p className="text-sm text-ink-soft">{result.explanation}</p>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
      <Link
        to={doneLink.to}
        className="block w-full rounded-full bg-ink py-3.5 text-center font-bold text-white hover:bg-ink-soft"
      >
        {doneLink.label}
      </Link>
    </div>
  )
}

interface ExerciseRunnerProps {
  exercises: (Exercise | DueExercise)[]
  /** Where to go once every question is answered. */
  doneLink: { to: string; label: string }
}

/** Asks the questions one by one, checks each on the server, then shows the score. */
export function ExerciseRunner({ exercises, doneLink }: ExerciseRunnerProps) {
  const [index, setIndex] = useState(0)
  const [answered, setAnswered] = useState<Answered[]>([])
  const [finished, setFinished] = useState(false)
  const exercise = exercises[index]
  const current = answered.find((a) => a.exercise.id === exercise?.id)
  const check = useMutation({
    mutationFn: (answer: string) => answerExercise(exercise.id, answer),
    onSuccess: (result) => setAnswered((prev) => [...prev, { exercise, result }]),
  })

  if (finished || !exercise) return <Summary answered={answered} doneLink={doneLink} />
  const isLast = index === exercises.length - 1
  const lesson = 'lesson' in exercise ? exercise.lesson : null
  const locked = check.isPending || current !== undefined

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between text-sm">
        <span className="text-muted tabular-nums">
          {index + 1} / {exercises.length}
        </span>
        <span className="flex items-center gap-2">
          {exercise.origin && (
            <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px]">
              {exercise.origin}
            </span>
          )}
          <span className="rounded-full bg-accent-soft px-2 py-0.5 text-[11px] font-bold text-accent-strong">
            {KIND_LABELS[exercise.kind]}
          </span>
        </span>
      </div>
      {lesson && (
        <Link to={`/lessons/${lesson.id}`} className="block text-xs text-accent hover:underline">
          {lesson.label} {lesson.title}
        </Link>
      )}
      <div className="space-y-2">
        <p className="text-sm text-muted">{INSTRUCTIONS[exercise.kind]}</p>
        <p className="font-serif text-xl leading-relaxed">{exercise.prompt}</p>
      </div>

      {exercise.kind === 'choice' ? (
        <div className="grid gap-2 sm:grid-cols-2">
          {exercise.choices.map((choice) => (
            <button
              key={choice}
              type="button"
              disabled={locked}
              onClick={() => check.mutate(choice)}
              className={`${chip} py-3 text-left`}
            >
              {choice}
            </button>
          ))}
        </div>
      ) : exercise.kind === 'reorder' ? (
        <Reorder
          key={exercise.id}
          pieces={exercise.choices}
          disabled={locked}
          onAnswer={check.mutate}
        />
      ) : (
        <Typed key={exercise.id} exercise={exercise} disabled={locked} onAnswer={check.mutate} />
      )}
      {check.isError && <ErrorAlert error={check.error} />}

      {current && (
        <div
          role="status"
          className={`space-y-2 rounded-2xl p-4 ${current.result.correct ? 'bg-accent-soft' : 'bg-red-50'}`}
        >
          <p
            className={`text-lg font-bold ${current.result.correct ? 'text-accent-strong' : 'text-red-700'}`}
          >
            {current.result.correct ? '正解' : '不正解'}
          </p>
          {!current.result.correct && (
            <>
              <p className="font-serif font-bold">正解: {current.result.answers[0]}</p>
              <p className="text-xs text-muted">明日もう一度出ます</p>
            </>
          )}
          {current.result.explanation && <p className="text-sm">{current.result.explanation}</p>}
          <button
            type="button"
            onClick={() => (isLast ? setFinished(true) : setIndex(index + 1))}
            className="mt-2 w-full rounded-full bg-ink py-3 font-bold text-white hover:bg-ink-soft"
          >
            {isLast ? '結果を見る' : '次へ'}
          </button>
        </div>
      )}
    </div>
  )
}
