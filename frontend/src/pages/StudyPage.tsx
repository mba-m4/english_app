import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { getStudyOverview, startStudySession } from '../api/study'
import { listTags } from '../api/tags'
import { QuizRunner, type AnsweredItem } from '../components/study/QuizRunner'
import { SessionSummary } from '../components/study/SessionSummary'
import { StudyHome } from '../components/study/StudyHome'
import type { QuizItem, SessionRequest } from '../types/study'

type Phase =
  | { name: 'home' }
  | { name: 'quiz'; items: QuizItem[]; listening: boolean }
  | { name: 'summary'; answers: AnsweredItem[] }

export function StudyPage() {
  const queryClient = useQueryClient()
  const [phase, setPhase] = useState<Phase>({ name: 'home' })
  const [tagId, setTagId] = useState<number>()
  const overview = useQuery({
    queryKey: ['study-overview', tagId],
    queryFn: () => getStudyOverview(tagId),
    placeholderData: keepPreviousData,
  })
  const tags = useQuery({ queryKey: ['tags'], queryFn: listTags })
  const start = useMutation({
    mutationFn: ({ request }: { request: SessionRequest; listening: boolean }) =>
      startStudySession(request),
    onSuccess: (items, { listening }) => {
      if (items.length > 0) setPhase({ name: 'quiz', items, listening })
    },
  })

  const finish = (answers: AnsweredItem[]) => {
    queryClient.invalidateQueries({ queryKey: ['study-overview'] })
    queryClient.invalidateQueries({ queryKey: ['study-stats'] })
    queryClient.invalidateQueries({ queryKey: ['study-board'] })
    queryClient.invalidateQueries({ queryKey: ['study-calendar'] })
    setPhase({ name: 'summary', answers })
  }
  const backHome = () => {
    start.reset()
    setPhase({ name: 'home' })
  }

  const error = overview.error ?? start.error

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold">学習</h2>

      {error && (
        <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
          {error.message}
        </p>
      )}

      {phase.name === 'quiz' ? (
        <QuizRunner
          items={phase.items}
          listening={phase.listening}
          timeLimitSeconds={overview.data?.time_limit_seconds ?? null}
          onFinish={finish}
        />
      ) : phase.name === 'summary' ? (
        <SessionSummary answers={phase.answers} onBack={backHome} />
      ) : !overview.data ? (
        !overview.isError && <p className="text-stone-500">読み込み中…</p>
      ) : overview.data.total === 0 && tagId === undefined ? (
        <p className="rounded-lg border border-dashed border-stone-300 p-8 text-center text-stone-500">
          まだ学習できるフレーズがありません。
          <Link to="/new" className="text-emerald-800 underline">
            新規登録
          </Link>
          から追加しましょう。
        </p>
      ) : (
        <>
          <StudyHome
            overview={overview.data}
            tags={tags.data ?? []}
            tagId={tagId}
            onTagChange={(id) => {
              start.reset()
              setTagId(id)
            }}
            starting={start.isPending}
            onStart={(request, listening) =>
              start.mutate({ request: { ...request, tag_id: tagId }, listening })
            }
          />
          {start.data && start.data.length === 0 && (
            <p className="text-sm text-stone-600">この範囲に出題できる項目がありません</p>
          )}
        </>
      )}
    </div>
  )
}
