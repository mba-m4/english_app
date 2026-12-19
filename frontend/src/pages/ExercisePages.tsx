import { useQuery } from '@tanstack/react-query'
import { useParams } from 'react-router'
import { dueExercises, getLesson, lessonExercises } from '../api/curriculum'
import { ExerciseRunner } from '../components/exercises/ExerciseRunner'
import { ErrorAlert, PageHeader } from '../components/TileGrid'

/** A lesson's check questions, from the lesson page. */
export function LessonPracticePage() {
  const id = Number(useParams().id)
  const lesson = useQuery({ queryKey: ['lesson', id], queryFn: () => getLesson(id) })
  // Fetched once per visit: answering moves them in the review schedule.
  const exercises = useQuery({
    queryKey: ['lesson-exercises', id],
    queryFn: () => lessonExercises(id),
    staleTime: Infinity,
  })

  const error = lesson.error ?? exercises.error
  if (error) return <ErrorAlert error={error} />
  if (!lesson.data || !exercises.data) return <p className="text-muted">読み込み中…</p>

  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <PageHeader title="確認問題" back={{ to: `/lessons/${id}`, label: '講義' }} />
        <p className="text-sm text-muted">
          {lesson.data.label} {lesson.data.title}
        </p>
      </div>
      {exercises.data.length === 0 ? (
        <p className="text-muted">この講義にはまだ確認問題がありません。</p>
      ) : (
        <ExerciseRunner
          exercises={exercises.data}
          doneLink={{ to: `/lessons/${id}`, label: '講義に戻る' }}
        />
      )}
    </div>
  )
}

/** Questions answered before that are due again today, across lessons. */
export function GrammarReviewPage() {
  const due = useQuery({ queryKey: ['due-exercises'], queryFn: dueExercises, staleTime: Infinity })

  if (due.isError) return <ErrorAlert error={due.error} />
  if (!due.data) return <p className="text-muted">読み込み中…</p>

  return (
    <div className="space-y-6">
      <PageHeader title="文法の復習" back={{ to: '/grammar', label: '英文法' }} />
      {due.data.length === 0 ? (
        <p className="text-muted">今日の復習はありません。</p>
      ) : (
        <ExerciseRunner exercises={due.data} doneLink={{ to: '/grammar', label: '英文法へ' }} />
      )}
    </div>
  )
}
