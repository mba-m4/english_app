import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router'
import { getLesson, markRead } from '../api/curriculum'
import { Markdown } from '../components/Markdown'
import { ErrorAlert, PageHeader } from '../components/TileGrid'
import type { Lesson } from '../types/curriculum'

/** Where the lesson's "back" goes: the grammar course, or its IELTS part. */
function backOf(lesson: Lesson): { to: string; label: string } {
  if (lesson.course === 'ielts' && lesson.chapter_key) {
    return { to: `/ielts/${lesson.chapter_key}`, label: lesson.chapter_title }
  }
  return { to: '/grammar', label: '英文法' }
}

export function LessonPage() {
  const id = Number(useParams().id)
  const queryClient = useQueryClient()
  const lesson = useQuery({ queryKey: ['lesson', id], queryFn: () => getLesson(id) })
  const read = useMutation({
    mutationFn: (value: boolean) => markRead(id, value),
    onSuccess: (saved) => {
      queryClient.setQueryData(['lesson', id], saved)
      queryClient.invalidateQueries({ queryKey: ['syllabus'] })
    },
  })

  if (lesson.isError) return <ErrorAlert error={lesson.error} />
  if (!lesson.data) return <p className="text-muted">読み込み中…</p>
  const data = lesson.data
  const askFor =
    data.course === 'grammar' ? '英文法の講義を作って' : `${data.chapter_title} の講義を作って`

  return (
    <article className="space-y-6">
      <div className="space-y-1">
        <PageHeader title={data.title} back={backOf(data)} />
        <p className="text-sm text-muted">
          {data.label}
          {data.cefr && `・CEFR ${data.cefr}`}
        </p>
      </div>

      {data.body === null ? (
        <p className="rounded-2xl border border-dashed border-line p-5 text-sm text-muted">
          {`まだ本文がありません。Claude Desktop で「${askFor}」と頼むと、目次の順にこの講義も書かれます。`}
        </p>
      ) : (
        <div>
          <Markdown>{data.body}</Markdown>
        </div>
      )}

      {data.body !== null && (
        <section aria-label="確認問題" className="space-y-2">
          {data.exercise_count > 0 ? (
            <Link
              to={`/lessons/${data.id}/practice`}
              className="block w-full rounded-full bg-accent py-3 text-center text-[15px] font-bold text-white hover:bg-accent-strong"
            >
              {`確認問題を解く（${data.exercise_count}問）`}
            </Link>
          ) : (
            <p className="rounded-2xl border border-dashed border-line p-4 text-sm text-muted">
              {
                '確認問題はまだありません。Claude Desktop で「この講義の確認問題を作って」と頼むと追加されます。'
              }
            </p>
          )}
        </section>
      )}

      {data.notes && (
        <section aria-label="補足・Q&A" className="rounded-2xl bg-line-soft/60 px-4 py-3">
          <h3 className="font-bold">補足・Q&A</h3>
          <Markdown>{data.notes}</Markdown>
        </section>
      )}

      {data.body !== null && (
        <button
          type="button"
          aria-pressed={data.read}
          disabled={read.isPending}
          onClick={() => read.mutate(!data.read)}
          className={`w-full rounded-full py-3 text-[15px] font-bold ${
            data.read
              ? 'border border-accent text-accent-strong'
              : 'bg-ink text-white hover:bg-ink-soft'
          }`}
        >
          {data.read ? '既読' : '読んだ'}
        </button>
      )}
      {read.isError && <ErrorAlert error={read.error} />}

      <nav aria-label="前後の講義" className="flex justify-between gap-3 text-sm">
        {data.prev_id ? (
          <Link to={`/lessons/${data.prev_id}`} className="text-accent hover:underline">
            ← 前の講義
          </Link>
        ) : (
          <span />
        )}
        {data.next_id && (
          <Link to={`/lessons/${data.next_id}`} className="text-accent hover:underline">
            次の講義 →
          </Link>
        )}
      </nav>
    </article>
  )
}
