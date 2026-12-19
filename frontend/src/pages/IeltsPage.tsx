import { Link } from 'react-router'
import { PageHeader } from '../components/TileGrid'

interface Part {
  name: string
  detail: string
  /** Set once the part is built. */
  to?: string
}

interface Skill {
  name: string
  minutes: string
  parts: Part[]
}

// General Training: Task 1 is a letter and Reading uses everyday and workplace texts.
const SKILLS: Skill[] = [
  {
    name: 'Writing',
    minutes: '60分',
    parts: [
      { name: 'Task 1', detail: '手紙（150語以上・20分）' },
      { name: 'Task 2', detail: 'エッセイ（250語以上・40分）', to: '/ielts/writing_task2' },
    ],
  },
  {
    name: 'Reading',
    minutes: '60分・40問',
    parts: [
      { name: 'Section 1', detail: '日常の短い文章（広告・案内）' },
      { name: 'Section 2', detail: '職場の文章（求人・規則・研修）' },
      { name: 'Section 3', detail: '一般的な話題の長文' },
    ],
  },
  {
    name: 'Listening',
    minutes: '約30分・40問',
    parts: [
      { name: 'Part 1', detail: '日常の会話（予約・問い合わせ）' },
      { name: 'Part 2', detail: '日常のひとり語り（案内・説明）' },
      { name: 'Part 3', detail: '学習・研修の場での会話' },
      { name: 'Part 4', detail: '講義・説明（ひとり）' },
    ],
  },
  {
    name: 'Speaking',
    minutes: '11〜14分',
    parts: [
      { name: 'Part 1', detail: '自分や身近な話題の質問' },
      { name: 'Part 2', detail: 'カードの話題で2分話す' },
      { name: 'Part 3', detail: 'Part 2 の話題を掘り下げる議論' },
    ],
  },
]

function PartRow({ part }: { part: Part }) {
  const text = (
    <span className="min-w-0 flex-1">
      <span className="block font-bold">{part.name}</span>
      <span className="block text-sm text-muted">{part.detail}</span>
    </span>
  )
  if (part.to) {
    return (
      <Link to={part.to} className="flex items-center gap-3 px-4 py-3.5 hover:text-accent">
        {text}
        <span aria-hidden="true" className="text-muted">
          ›
        </span>
      </Link>
    )
  }
  return (
    <div className="flex items-center gap-3 px-4 py-3.5">
      {text}
      <span className="shrink-0 rounded-full bg-line-soft px-2.5 py-0.5 text-[11px] text-muted">
        準備中
      </span>
    </div>
  )
}

/** The IELTS course: each skill and its parts, to practise one part at a time. */
export function IeltsPage() {
  return (
    <div className="space-y-8">
      <div className="space-y-1">
        <PageHeader title="IELTS" back={{ to: '/', label: 'ホーム' }} />
        <p className="text-sm text-muted">General Training・パートごとに練習</p>
      </div>
      {SKILLS.map((skill) => (
        <section key={skill.name} aria-label={skill.name} className="space-y-2">
          <h3 className="flex items-baseline gap-2">
            <span className="text-lg font-bold">{skill.name}</span>
            <span className="text-sm text-muted">{skill.minutes}</span>
          </h3>
          <ul className="divide-y divide-line-soft rounded-2xl border border-line">
            {skill.parts.map((part) => (
              <li key={part.name}>
                <PartRow part={part} />
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  )
}
