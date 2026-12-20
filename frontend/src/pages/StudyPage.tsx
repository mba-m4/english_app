import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate, useSearchParams } from 'react-router'
import { getStudyOverview, startStudySession } from '../api/study'
import { listTopics } from '../api/ielts'
import { listTags } from '../api/tags'
import { fillConfusables, fillPronunciations } from '../api/vocab'
import { QuizRunner, type AnsweredItem } from '../components/study/QuizRunner'
import { SessionSummary } from '../components/study/SessionSummary'
import { StudyHome } from '../components/study/StudyHome'
import { isWholeBook, parseSlice, sliceQuery, sliceTitle } from '../lib/slice'
import type { TagWithCount } from '../types/entry'
import type { Topic } from '../types/ielts'
import type { QuizItem, SessionRequest, StudySlice } from '../types/study'
import { CEFR_LEVELS } from '../types/vocab'

/** A scene's name, or an IELTS topic's as "IELTS 教育". */
function tagName(id: number | undefined, tags: TagWithCount[], topics: Topic[]) {
  const topic = topics.find((t) => t.id === id)
  return topic ? `IELTS ${topic.name}` : tags.find((t) => t.id === id)?.name
}

/** The sections of the word book, as on the home tiles, to pick what to study. */
function RangePicker({
  slice,
  tags,
  topics,
}: {
  slice: StudySlice
  tags: TagWithCount[]
  topics: Topic[]
}) {
  const [, setSearchParams] = useSearchParams()
  const current = sliceQuery(slice)
  const groups: { label?: string; options: { value: string; label: string }[] }[] = [
    {
      options: [
        { value: '', label: 'すべて（単語と熟語）' },
        { value: 'kind=word', label: '単語だけ' },
        { value: 'kind=idiom', label: '熟語・句動詞' },
        { value: 'added=today', label: '今日登録した単語' },
        { value: 'added=week', label: '7日以内に登録した単語' },
      ],
    },
    {
      label: 'CEFR別',
      options: [...CEFR_LEVELS, 'none' as const].map((cefr) => ({
        value: sliceQuery({ cefr }),
        label: sliceTitle({ cefr }),
      })),
    },
    {
      label: 'シーン別',
      options: tags.map((tag) => ({ value: sliceQuery({ tagId: tag.id }), label: tag.name })),
    },
  ]
  const known = groups.some((g) => g.options.some((o) => o.value === current))

  return (
    <label className="flex items-center gap-3 text-sm">
      <span className="shrink-0 font-bold">範囲</span>
      <select
        aria-label="学習する範囲"
        value={current}
        onChange={(e) => setSearchParams(new URLSearchParams(e.target.value), { replace: true })}
        className="min-w-0 flex-1 rounded-xl border border-line bg-white px-3 py-2"
      >
        {/* A combination opened from a word list, e.g. a level within a scene. */}
        {!known && (
          <option value={current}>{sliceTitle(slice, tagName(slice.tagId, tags, topics))}</option>
        )}
        {groups.map((group, i) =>
          group.label
            ? group.options.length > 0 && (
                <optgroup key={group.label} label={group.label}>
                  {group.options.map((o) => (
                    <option key={o.value} value={o.value}>
                      {o.label}
                    </option>
                  ))}
                </optgroup>
              )
            : group.options.map((o) => (
                <option key={`${i}-${o.value}`} value={o.value}>
                  {o.label}
                </option>
              )),
        )}
      </select>
    </label>
  )
}

/** What the /study history entry remembers, so going back to it shows the results again. */
interface SummaryState {
  summary?: { answers: AnsweredItem[]; listening: boolean; scrollTop?: number }
}

type Phase =
  | { name: 'home' }
  | { name: 'quiz'; items: QuizItem[]; listening: boolean }
  | { name: 'summary'; answers: AnsweredItem[]; listening: boolean; scrollTop?: number }

export function StudyPage() {
  const queryClient = useQueryClient()
  const location = useLocation()
  const navigate = useNavigate()
  const saved = (location.state as SummaryState | null)?.summary
  const [phase, setPhase] = useState<Phase>(
    saved ? { name: 'summary', ...saved } : { name: 'home' },
  )
  // Opening the study tab again is a fresh start; coming back from a word keeps the results.
  const [seenKey, setSeenKey] = useState(location.key)
  if (location.key !== seenKey) {
    setSeenKey(location.key)
    if (phase.name === 'summary' && !saved) setPhase({ name: 'home' })
  }
  const remember = (summary: SummaryState['summary']) =>
    navigate({ search: location.search }, { replace: true, state: { summary } })
  // Which words to study comes from the URL, e.g. /study?cefr=B1 from a word list.
  const [searchParams] = useSearchParams()
  const slice = parseSlice(searchParams)
  const overview = useQuery({
    queryKey: ['study-overview', slice],
    queryFn: () => getStudyOverview(slice),
    placeholderData: keepPreviousData,
  })
  const tags = useQuery({ queryKey: ['tags'], queryFn: listTags })
  const topics = useQuery({ queryKey: ['ielts-topics'], queryFn: listTopics })
  // Words registered since the last visit get their pronunciation and look-alike
  // wrong choices in the background.
  useQuery({
    queryKey: ['pronunciations'],
    queryFn: fillPronunciations,
    staleTime: Infinity,
    retry: false,
  })
  useQuery({
    queryKey: ['confusables'],
    queryFn: fillConfusables,
    staleTime: Infinity,
    retry: false,
  })
  const start = useMutation({
    mutationFn: ({ request }: { request: SessionRequest; listening: boolean }) =>
      startStudySession(request),
    onSuccess: (items, { listening }) => {
      if (items.length > 0) setPhase({ name: 'quiz', items, listening })
    },
  })

  // Today's menu opens /study?start=today: the test starts at once, with the due reviews
  // first and then new words (the session's own order), once; the URL drops the flag.
  const startToday = searchParams.get('start') === 'today'
  const startedToday = useRef(false)
  useEffect(() => {
    if (!startToday || !overview.data || startedToday.current) return
    startedToday.current = true
    navigate({ search: sliceQuery(slice) }, { replace: true })
    start.mutate({
      request: {
        status: 'all',
        limit: overview.data.session_size,
        quiz_type: 'ja_to_en',
        kind: slice.kind,
        cefr: slice.cefr,
        tag_id: slice.tagId,
        added: slice.added,
      },
      listening: false,
    })
  }, [startToday, overview.data, slice, navigate, start])

  const finish = (answers: AnsweredItem[]) => {
    queryClient.invalidateQueries({ queryKey: ['study-overview'] })
    queryClient.invalidateQueries({ queryKey: ['study-stats'] })
    queryClient.invalidateQueries({ queryKey: ['study-board'] })
    queryClient.invalidateQueries({ queryKey: ['study-progress'] })
    queryClient.invalidateQueries({ queryKey: ['study-calendar'] })
    const listening = phase.name === 'quiz' && phase.listening
    setPhase({ name: 'summary', answers, listening })
    remember({ answers, listening })
  }
  const backHome = () => {
    start.reset()
    setPhase({ name: 'home' })
    remember(undefined)
  }

  const error = overview.error ?? start.error

  return (
    <div className="space-y-4">
      <h2 className="text-[26px] font-bold tracking-wide">学習</h2>
      {phase.name === 'home' && (
        <RangePicker slice={slice} tags={tags.data ?? []} topics={topics.data ?? []} />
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
          autoExplanation={overview.data?.auto_explanation}
          onFinish={finish}
          onQuit={(answers) => (answers.length > 0 ? finish(answers) : backHome())}
        />
      ) : phase.name === 'summary' ? (
        <SessionSummary
          answers={phase.answers}
          scrollTop={phase.scrollTop}
          onOpenWord={(scrollTop) =>
            remember({ answers: phase.answers, listening: phase.listening, scrollTop })
          }
          onBack={backHome}
          onRetry={(items) => {
            remember(undefined)
            setPhase({ name: 'quiz', items, listening: phase.listening })
          }}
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
