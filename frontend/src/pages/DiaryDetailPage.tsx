import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { deleteDiary, getDiary } from '../api/diary'
import { CefrBadge } from '../components/CefrBadge'
import { Ipa } from '../components/Ipa'
import { SpeakButton } from '../components/SpeakButton'
import { ErrorAlert } from '../components/TileGrid'
import { CATEGORY_LABELS, CRITERIA, formatBand, formatDiaryDate, markPhrases } from '../lib/diary'
import type { Diary, DiaryWord } from '../types/diary'

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="space-y-3">
      <h3 className="border-b border-line pb-1 text-lg font-bold">{title}</h3>
      {children}
    </section>
  )
}

/** The text with the given phrases struck out (what was wrong) or highlighted (the fix). */
interface MarkedProps {
  text: string
  phrases: string[]
  /** del: what was wrong; ins: what it became; mark: what the AI's version does better. */
  as: 'del' | 'ins' | 'mark'
}

function Marked({ text, phrases, as }: MarkedProps) {
  return (
    <p className="font-serif text-[17px] leading-relaxed whitespace-pre-wrap">
      {markPhrases(text, phrases).map((s, i) =>
        !s.marked ? (
          s.text
        ) : as === 'del' ? (
          <del key={i} className="text-red-700 decoration-red-400 decoration-2">
            {s.text}
          </del>
        ) : as === 'mark' ? (
          <mark key={i} className="rounded bg-amber-100 px-0.5 text-ink">
            {s.text}
          </mark>
        ) : (
          <ins
            key={i}
            className="rounded bg-accent-soft px-0.5 font-bold text-accent-strong no-underline"
          >
            {s.text}
          </ins>
        ),
      )}
    </p>
  )
}

function Scores({ diary }: { diary: Diary }) {
  return (
    <section aria-label="IELTS 評価" className="space-y-3 rounded-2xl bg-line-soft p-3 sm:p-4">
      <div className="grid grid-cols-5 gap-1.5 text-center sm:gap-2">
        <div className="flex flex-col justify-center rounded-xl bg-accent-strong py-1.5 text-white">
          <span className="text-[10px] font-bold tracking-wide">Overall</span>
          <span className="text-2xl font-bold">{formatBand(diary.overall_band)}</span>
        </div>
        {CRITERIA.map(({ key, short, ja }) => (
          <div key={key} className="flex flex-col justify-center rounded-xl bg-white py-1.5">
            <span className="text-[10px] font-bold text-muted">{short}</span>
            <span className="text-xl font-bold text-accent-strong">{diary.scores[key].band}</span>
            <span className="truncate px-0.5 text-[10px] text-muted">{ja}</span>
          </div>
        ))}
      </div>
      {diary.comment && (
        <p className="rounded-xl bg-white p-3 text-sm">
          <span className="mr-2 font-bold text-ink-soft">総評</span>
          {diary.comment}
        </p>
      )}
      <details className="group">
        <summary className="cursor-pointer text-sm text-accent hover:underline">
          観点ごとの理由
        </summary>
        <ul className="mt-2 grid gap-2 sm:grid-cols-2">
          {CRITERIA.map(({ key, short, name, ja }) => {
            const score = diary.scores[key]
            return (
              <li
                key={key}
                aria-label={`${name} ${score.band}`}
                className="flex gap-3 rounded-xl bg-white p-3"
              >
                <span className="w-6 shrink-0 text-center text-xl font-bold text-accent-strong">
                  {score.band}
                </span>
                <div className="min-w-0 space-y-0.5">
                  <p className="text-xs font-bold text-ink-soft">
                    {short}・{name}（{ja}）
                  </p>
                  {score.comment && <p className="text-sm">{score.comment}</p>}
                </div>
              </li>
            )
          })}
        </ul>
        <p className="mt-2 text-xs text-muted">
          IELTS Writing の4観点（0〜9）。Overall はその平均を0.5刻みにしたもの
        </p>
      </details>
    </section>
  )
}

function WordList({ label, words }: { label: string; words: DiaryWord[] }) {
  if (words.length === 0) return null
  return (
    <div className="space-y-2">
      <h4 className="text-sm font-bold text-ink-soft">{label}</h4>
      <ul aria-label={label} className="divide-y divide-line rounded-2xl border border-line">
        {words.map((w) => (
          <li key={w.vocab_id}>
            <Link
              to={`/vocab/${w.vocab_id}`}
              className="flex items-center gap-3 px-4 py-2.5 hover:bg-line-soft"
            >
              <div className="min-w-0 flex-1">
                <p className="flex flex-wrap items-baseline gap-x-2">
                  <span className="font-serif text-lg font-bold">{w.headword}</span>
                  <Ipa ipa={w.ipa} className="text-sm" />
                </p>
                <p className="text-sm text-ink-soft">{w.meaning_ja}</p>
              </div>
              <CefrBadge cefr={w.cefr} />
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function DiaryDetailPage() {
  const id = Number(useParams().id)
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const diary = useQuery({ queryKey: ['diary', id], queryFn: () => getDiary(id) })
  const remove = useMutation({
    mutationFn: () => deleteDiary(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['diaries'] })
      navigate('/diary')
    },
  })

  if (diary.isError) return <ErrorAlert error={diary.error} />
  if (!diary.data) return <p className="text-muted">読み込み中…</p>
  const data = diary.data

  return (
    <div className="space-y-8">
      <header className="space-y-1">
        <Link to="/diary" className="text-sm text-accent hover:underline">
          ← 英語日記
        </Link>
        <h2 className="text-[26px] font-bold tracking-wide">{formatDiaryDate(data.written_on)}</h2>
      </header>

      <Scores diary={data} />

      <Section title="日記">
        <Marked
          text={data.original_text}
          phrases={data.corrections.map((c) => c.original)}
          as="del"
        />
      </Section>

      <Section title="添削">
        <Marked
          text={data.corrected_text}
          phrases={data.corrections.map((c) => c.corrected)}
          as="ins"
        />
        {data.corrections.length > 0 && (
          <ul className="space-y-2">
            {data.corrections.map((c) => (
              <li key={c.id} className="space-y-1 rounded-xl border border-line p-3">
                <p className="flex flex-wrap items-center gap-2">
                  <span className="font-serif text-red-700 line-through decoration-red-400">
                    {c.original}
                  </span>
                  <span aria-hidden className="text-muted">
                    →
                  </span>
                  <span className="font-serif font-bold text-accent-strong">{c.corrected}</span>
                  <span className="rounded-full bg-line-soft px-2 py-0.5 text-[11px] text-muted">
                    {CATEGORY_LABELS[c.category]}
                  </span>
                </p>
                <p className="text-sm text-ink-soft">{c.explanation}</p>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title="AIが書くなら">
        <div className="flex items-start gap-2">
          <SpeakButton text={data.model_text} />
          <div className="min-w-0 flex-1 space-y-2">
            <Marked
              text={data.model_text}
              phrases={(data.model_notes ?? []).map((n) => n.model)}
              as="mark"
            />
            {data.model_translation && (
              <p className="text-sm whitespace-pre-wrap text-muted">{data.model_translation}</p>
            )}
          </div>
        </div>
        {data.model_notes && data.model_notes.length > 0 && (
          <div className="space-y-2">
            <h4 id="model-notes" className="text-sm font-bold text-ink-soft">
              添削版との違い
            </h4>
            <ul aria-labelledby="model-notes" className="space-y-2">
              {data.model_notes.map((n) => (
                <li key={n.id} className="space-y-1 rounded-xl border border-line p-3">
                  <p className="flex flex-wrap items-center gap-2">
                    {n.corrected ? (
                      <>
                        <span className="font-serif text-ink-soft">{n.corrected}</span>
                        <span aria-hidden className="text-muted">
                          →
                        </span>
                      </>
                    ) : (
                      <span className="rounded-full bg-line-soft px-2 py-0.5 text-[11px] text-muted">
                        追加
                      </span>
                    )}
                    <span className="rounded bg-amber-100 px-0.5 font-serif font-bold">
                      {n.model}
                    </span>
                  </p>
                  <p className="text-sm text-ink-soft">{n.explanation}</p>
                </li>
              ))}
            </ul>
          </div>
        )}
      </Section>

      <Section title="単語">
        {data.words.length === 0 ? (
          <p className="text-sm text-muted">この日記の単語はありません。</p>
        ) : (
          <div className="space-y-4">
            <WordList label="使った単語" words={data.words.filter((w) => w.role === 'used')} />
            <WordList
              label="覚えたい表現"
              words={data.words.filter((w) => w.role === 'suggested')}
            />
          </div>
        )}
      </Section>

      <button
        type="button"
        onClick={() => {
          if (window.confirm('この日記を削除しますか？（単語帳の単語は残ります）')) remove.mutate()
        }}
        className="text-sm text-red-700 hover:underline"
      >
        この日記を削除
      </button>
      {remove.isError && <ErrorAlert error={remove.error} />}
    </div>
  )
}
