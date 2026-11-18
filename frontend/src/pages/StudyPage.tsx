import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { getStudyOverview, startStudySession } from '../api/study'
import { listTags } from '../api/tags'
import { QuizRunner, type AnsweredItem } from '../components/study/QuizRunner'
import { SessionSummary } from '../components/study/SessionSummary'
import { StudyHome } from '../components/study/StudyHome'
import { isWholeBook, parseSlice, sliceTitle } from '../lib/slice'
import type { QuizItem, SessionRequest } from '../types/study'

type Phase =
  | { name: 'home' }
  | { name: 'quiz'; items: QuizItem[]; listening: boolean }
  | { name: 'summary'; answers: AnsweredItem[]; listening: boolean }

export function StudyPage() {
  const queryClient = useQueryClient()
  const [phase, setPhase] = useState<Phase>({ name: 'home' })
  // Which words to study comes from the URL, e.g. /study?cefr=B1 from a word list.
  const [searchParams] = useSearchParams()
  const slice = parseSlice(searchParams)
  const overview = useQuery({
    queryKey: ['study-overview', slice],
    queryFn: () => getStudyOverview(slice),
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
    queryClient.invalidateQueries({ queryKey: ['study-progress'] })
    queryClient.invalidateQueries({ queryKey: ['study-calendar'] })
    setPhase((prev) => ({
      name: 'summary',
      answers,
      listening: prev.name === 'quiz' && prev.listening,
    }))
  }
  const backHome = () => {
    start.reset()
    setPhase({ name: 'home' })
  }

  const error = overview.error ?? start.error

  return (
    <div className="space-y-4">
      <h2 className="text-[26px] font-bold tracking-wide">学習</h2>
      {!isWholeBook(slice) && phase.name === 'home' && (
        <p className="flex items-center gap-3 text-sm">
          <span className="font-bold">
            範囲: {sliceTitle(slice, tags.data?.find((t) => t.id === slice.tagId)?.name)}
          </span>
          <Link to="/study" className="text-accent hover:underline">
            すべての単語にする
          </Link>
        </p>
      )}

      {error && (
        <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
          {error.message}
        </p>
      )}

      {phase.name === 'quiz' ? (
        <QuizRunner
          items={phase.items}
          listening={phase.listening}
          timeLimitSeconds={overview.data?.time_limit_seconds ?? null}
          onFinish={finish}
          onQuit={(answers) => (answers.length > 0 ? finish(answers) : backHome())}
        />
      ) : phase.name === 'summary' ? (
        <SessionSummary
          answers={phase.answers}
          onBack={backHome}
          onRetry={(items) => setPhase({ name: 'quiz', items, listening: phase.listening })}
        />
      ) : !overview.data ? (
        !overview.isError && <p className="text-muted">読み込み中…</p>
      ) : overview.data.total === 0 && isWholeBook(slice) ? (
        <p className="rounded-lg border border-dashed border-line p-8 text-center text-muted">
          まだ学習できる単語がありません。
          <Link to="/new" className="text-accent underline">
            翻訳
          </Link>
          して単語帳に追加しましょう。
        </p>
      ) : (
        <>
          <StudyHome
            overview={overview.data}
            starting={start.isPending}
            onStart={(request, listening) =>
              start.mutate({
                request: {
                  ...request,
                  kind: slice.kind,
                  cefr: slice.cefr,
                  tag_id: slice.tagId,
                  added: slice.added,
                },
                listening,
              })
            }
          />
          {start.data && start.data.length === 0 && (
            <p className="text-sm text-muted">この範囲に出題できる項目がありません</p>
          )}
        </>
      )}
    </div>
  )
}
