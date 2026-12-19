import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { dueExercises, getSyllabus, moveLesson } from '../api/curriculum'
import { ErrorAlert, PageHeader } from '../components/TileGrid'
import { nextLesson, progressText } from '../lib/curriculum'
import type { Chapter, LessonSummary } from '../types/curriculum'

function State({ lesson }: { lesson: LessonSummary }) {
  if (lesson.read) return <span className="text-[11px] font-bold text-accent-strong">既読</span>
  if (lesson.written) return <span className="text-[11px] text-ink-soft">未読</span>
  return <span className="text-[11px] text-muted">未作成</span>
}

function LessonRow({ lesson }: { lesson: LessonSummary }) {
  return (
    <Link
      to={`/lessons/${lesson.id}`}
      className={`flex items-center gap-3 px-4 py-3 hover:text-accent ${lesson.written ? '' : 'text-muted'}`}
    >
      <span className="w-8 shrink-0 text-right text-sm text-muted tabular-nums">
        {lesson.label}
      </span>
      <span className="min-w-0 flex-1">
        {lesson.focus && (
          <span aria-label="重要" className="mr-1 text-amber-500">
            ★
          </span>
        )}
        {lesson.title}
      </span>
      {lesson.cefr && <span className="shrink-0 text-[11px] text-muted">{lesson.cefr}</span>}
      <span className="w-10 shrink-0 text-right">
        <State lesson={lesson} />
      </span>
    </Link>
  )
}

function ChapterSection({ chapter, sorting }: { chapter: Chapter; sorting: boolean }) {
  const queryClient = useQueryClient()
  const move = useMutation({
    mutationFn: ({ id, position }: { id: number; position: number }) => moveLesson(id, position),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['syllabus'] }),
  })
  const name = chapter.personal ? chapter.title : `${chapter.label} ${chapter.title}`

  return (
    <section aria-label={name} className="space-y-2">
      <h3 className="flex items-baseline gap-2">
        {!chapter.personal && <span className="text-sm text-muted">{chapter.label}</span>}
        <span className="text-lg font-bold">{chapter.title}</span>
      </h3>
      {chapter.lessons.length === 0 ? (
        <p className="rounded-2xl border border-dashed border-line p-4 text-sm text-muted">
          {chapter.personal
            ? 'あなたの弱点に合わせた補習の講義がここに入ります。Claude Desktop で「今週の振り返りをして」と頼むと、日記やテストの間違いから足してくれます。'
            : 'まだ講義がありません。'}
        </p>
      ) : (
        <ul className="divide-y divide-line-soft rounded-2xl border border-line">
          {chapter.lessons.map((lesson, i) => (
            <li key={lesson.id} className="flex items-center">
              <div className="min-w-0 flex-1">
                <LessonRow lesson={lesson} />
              </div>
              {sorting && (
                <div className="flex shrink-0 gap-1 pr-3">
                  {(['上', '下'] as const).map((dir) => {
                    const to = dir === '上' ? i - 1 : i + 1
                    return (
                      <button
                        key={dir}
                        type="button"
                        aria-label={`${lesson.title}を${dir}へ`}
                        disabled={to < 0 || to >= chapter.lessons.length || move.isPending}
                        onClick={() => move.mutate({ id: lesson.id, position: to })}
                        className="size-8 rounded-full border border-line text-sm disabled:opacity-30"
                      >
                        {dir === '上' ? '▲' : '▼'}
                      </button>
                    )
                  })}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
      {move.isError && <ErrorAlert error={move.error} />}
    </section>
  )
}

/** The grammar course: its syllabus chapter by chapter, the next lesson first. */
export function GrammarPage() {
  const syllabus = useQuery({
    queryKey: ['syllabus', 'grammar'],
    queryFn: () => getSyllabus('grammar'),
  })
  const [sorting, setSorting] = useState(false)
  const due = useQuery({ queryKey: ['due-exercises'], queryFn: dueExercises })

  if (syllabus.isError) return <ErrorAlert error={syllabus.error} />
  if (!syllabus.data) return <p className="text-muted">読み込み中…</p>
  const next = nextLesson(syllabus.data)

  return (
    <div className="space-y-8">
      <div className="space-y-1">
        <PageHeader title="英文法" back={{ to: '/', label: 'ホーム' }} />
        <p className="text-sm text-muted">{progressText(syllabus.data)}</p>
      </div>
      {next && (
        <Link
          to={`/lessons/${next.id}`}
          className="block space-y-1 rounded-2xl bg-accent p-5 text-white hover:bg-accent-strong"
        >
          <span className="block text-sm opacity-90">次の講義</span>
          <span className="block text-xl font-bold">
            {next.label} {next.title}
          </span>
        </Link>
      )}
      {due.data && due.data.length > 0 && (
        <Link
          to="/grammar/review"
          className="flex items-center justify-between rounded-2xl border border-accent px-5 py-4 hover:bg-accent-soft"
        >
          <span className="font-bold">今日の復習 {due.data.length}問</span>
          <span aria-hidden="true" className="text-accent">
            ›
          </span>
        </Link>
      )}
      <div className="flex justify-end">
        <button
          type="button"
          onClick={() => setSorting((s) => !s)}
          className="rounded-full border border-line px-3 py-1 text-sm hover:border-accent"
        >
          {sorting ? '完了' : '並べ替え'}
        </button>
      </div>
      {syllabus.data.chapters.map((chapter) => (
        <ChapterSection key={chapter.id} chapter={chapter} sorting={sorting} />
      ))}
    </div>
  )
}
