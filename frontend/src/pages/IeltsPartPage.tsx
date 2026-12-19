import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { Link, useParams } from 'react-router'
import { getSyllabus } from '../api/curriculum'
import { listEssays, listPrompts } from '../api/ielts'
import { ErrorAlert, PageHeader } from '../components/TileGrid'
import { formatBand } from '../lib/diary'
import { ESSAY_TYPE_LABELS, isIeltsPart, PARTS } from '../lib/ielts'
import type { IeltsPart, WritingPart } from '../types/ielts'

function Block({
  title,
  detail,
  children,
}: {
  title: string
  detail?: string
  children: ReactNode
}) {
  return (
    <section aria-label={title} className="space-y-2">
      <h3 className="flex items-baseline gap-2">
        <span className="text-lg font-bold">{title}</span>
        {detail && <span className="text-sm text-muted">{detail}</span>}
      </h3>
      {children}
    </section>
  )
}

/** What to ask Claude Desktop for, when there is nothing here yet. */
function Ask({ children }: { children: ReactNode }) {
  return (
    <p className="rounded-2xl border border-dashed border-line p-4 text-sm text-muted">
      {children}
    </p>
  )
}

/** Task 2, Section 1, Part 3: how the part is called once the skill is clear. */
function shortLabel(part: IeltsPart): string {
  return PARTS[part].label.replace(/^(Writing|Reading|Listening|Speaking) /, '')
}

const card = 'block rounded-2xl border border-line px-4 py-3 hover:border-accent'

function Lessons({ part }: { part: IeltsPart }) {
  const syllabus = useQuery({
    queryKey: ['syllabus', 'ielts'],
    queryFn: () => getSyllabus('ielts'),
  })
  if (syllabus.isError) return <ErrorAlert error={syllabus.error} />
  if (!syllabus.data) return null
  const lessons = syllabus.data.chapters.find((c) => c.key === part)?.lessons ?? []
  if (lessons.length === 0) {
    return (
      <Ask>{`まだ講義がありません。Claude Desktop で「IELTS ${shortLabel(part)} の講義を作って」と頼むと、ここに追加されます。`}</Ask>
    )
  }
  return (
    <ul className="space-y-2">
      {lessons.map((l) => (
        <li key={l.id}>
          <Link to={`/lessons/${l.id}`} className={`${card} flex items-center gap-3`}>
            <span className="min-w-0 flex-1 font-bold">{l.title}</span>
            {!l.written && <span className="text-[11px] text-muted">未作成</span>}
            {l.read && <span className="text-[11px] font-bold text-accent-strong">既読</span>}
            <span aria-hidden="true" className="text-muted">
              ›
            </span>
          </Link>
        </li>
      ))}
    </ul>
  )
}

function Prompts({ part }: { part: WritingPart }) {
  const prompts = useQuery({ queryKey: ['ielts-prompts', part], queryFn: () => listPrompts(part) })
  if (prompts.isError) return <ErrorAlert error={prompts.error} />
  if (!prompts.data) return null
  if (prompts.data.length === 0) {
    return (
      <Ask>{`まだお題がありません。Claude Desktop で「${shortLabel(part)} のお題を5つ作って」と頼むと、ここに追加されます。`}</Ask>
    )
  }
  return (
    <ul className="space-y-2">
      {prompts.data.map((p) => (
        <li key={p.id}>
          <Link to={`/ielts/${part}/write/${p.id}`} className={`${card} space-y-1.5`}>
            <span className="flex items-center gap-2 text-[11px]">
              {p.essay_type && (
                <span className="rounded-full bg-accent-soft px-2 py-0.5 font-bold text-accent-strong">
                  {ESSAY_TYPE_LABELS[p.essay_type] ?? p.essay_type}
                </span>
              )}
              <span className="text-muted">
                {p.essay_count > 0 ? `${p.essay_count}回書いた` : 'まだ書いていない'}
              </span>
            </span>
            <span className="line-clamp-3 font-serif">{p.prompt}</span>
          </Link>
        </li>
      ))}
    </ul>
  )
}

function monthDay(iso: string): string {
  const [, m, d] = iso.slice(0, 10).split('-').map(Number)
  return `${m}/${d}`
}

function Essays({ part }: { part: WritingPart }) {
  const essays = useQuery({ queryKey: ['ielts-essays'], queryFn: listEssays })
  if (essays.isError) return <ErrorAlert error={essays.error} />
  const mine = essays.data?.filter((e) => e.part === part)
  if (!mine) return null
  if (mine.length === 0)
    return <p className="text-sm text-muted">まだ書いたエッセイはありません。</p>
  return (
    <ul className="space-y-2">
      {mine.map((e) => (
        <li key={e.id}>
          <Link to={`/ielts/essays/${e.id}`} className={`${card} flex items-center gap-3`}>
            <span className="min-w-0 flex-1 space-y-0.5">
              <span className="block text-xs text-muted">
                {monthDay(e.submitted_at)}・{e.word_count}語
              </span>
              <span className="line-clamp-1 font-serif text-sm">{e.prompt}</span>
            </span>
            {e.overall_band === null ? (
              <span className="shrink-0 rounded-full bg-line-soft px-2.5 py-0.5 text-[11px] text-muted">
                採点待ち
              </span>
            ) : (
              <span className="shrink-0 rounded-xl bg-accent-strong px-2.5 py-1 text-lg font-bold text-white">
                {formatBand(e.overall_band)}
              </span>
            )}
          </Link>
        </li>
      ))}
    </ul>
  )
}

/** One IELTS part: its lessons, then practice, then what was written. */
export function IeltsPartPage() {
  const { part } = useParams()
  if (!isIeltsPart(part)) return <ErrorAlert error={new Error('指定されたパートがありません')} />
  const info = PARTS[part]
  const writing = part === 'writing_task1' || part === 'writing_task2'

  return (
    <div className="space-y-8">
      <PageHeader title={info.label} back={{ to: '/ielts', label: 'IELTS' }} />
      <Block title="講義">
        <Lessons part={part} />
      </Block>
      {writing && (
        <>
          <Block title="練習" detail={`${info.minutes}分・${info.minWords}語以上`}>
            <Prompts part={part} />
          </Block>
          <Block title="書いたエッセイ">
            <Essays part={part} />
          </Block>
        </>
      )}
    </div>
  )
}
