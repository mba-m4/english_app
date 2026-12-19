import { useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { getSyllabus } from '../api/curriculum'
import { listDiaries } from '../api/diary'
import { getStudyProgress } from '../api/study'
import { getVocabOverview } from '../api/vocab'
import { ProgressRing } from '../components/ProgressRing'
import { TodayMenu } from '../components/TodayMenu'
import { progressText } from '../lib/curriculum'
import { formatBand } from '../lib/diary'
import type { RecallCounts } from '../types/study'

interface Course {
  to: string
  title: string
  detail: ReactNode
  status?: ReactNode
  progress?: RecallCounts
}

/** One large card per course: what it is and how it is going. */
function CourseCard({ course }: { course: Course }) {
  return (
    <Link
      to={course.to}
      className="flex items-center gap-4 rounded-2xl border border-line bg-white p-5 transition-colors hover:border-accent"
    >
      <span className="min-w-0 flex-1 space-y-1">
        <span className="block text-xl font-bold">{course.title}</span>
        <span className="block text-sm text-muted">{course.detail}</span>
        {course.status && (
          <span className="block text-sm font-bold text-accent-strong">{course.status}</span>
        )}
      </span>
      {course.progress && <ProgressRing counts={course.progress} />}
      <span aria-hidden="true" className="text-xl text-muted">
        ›
      </span>
    </Link>
  )
}

function monthDay(day: string): string {
  const [, m, d] = day.split('-').map(Number)
  return `${m}/${d}`
}

/** The English app's front page: the courses to pick from. */
export function HomePage() {
  const words = useQuery({ queryKey: ['vocab-overview'], queryFn: getVocabOverview }).data
  const progress = useQuery({ queryKey: ['study-progress'], queryFn: getStudyProgress }).data
  const diaries = useQuery({ queryKey: ['diaries'], queryFn: listDiaries }).data
  const grammar = useQuery({
    queryKey: ['syllabus', 'grammar'],
    queryFn: () => getSyllabus('grammar'),
  }).data
  const latest = diaries?.[0]

  const courses: Course[] = [
    {
      to: '/words',
      title: '単語',
      detail: '自分の英語から育つ単語帳と学習テスト',
      status: words && `${words.total}語・熟語`,
      progress: progress?.all,
    },
    {
      to: '/grammar',
      title: '英文法',
      detail: 'A2〜C1 の文法を目次の順に。講義は Claude が書く',
      status: grammar && progressText(grammar),
    },
    {
      to: '/ielts',
      title: 'IELTS',
      detail: 'General Training・4技能をパート別に',
    },
    {
      to: '/diary',
      title: '英語日記',
      detail: 'Claude で添削・IELTS の観点で採点',
      status:
        diaries &&
        (latest
          ? `最新 ${monthDay(latest.written_on)}・Overall ${formatBand(latest.overall_band)}`
          : 'まだ日記がありません'),
    },
  ]

  return (
    <div className="space-y-5">
      <h2 className="text-[26px] font-bold tracking-wide">英語アプリ</h2>
      <TodayMenu />
      <ul className="space-y-3">
        {courses.map((course) => (
          <li key={course.to}>
            <CourseCard course={course} />
          </li>
        ))}
      </ul>
    </div>
  )
}
