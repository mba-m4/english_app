import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { listDiaries } from '../api/diary'
import { ErrorAlert, PageHeader } from '../components/TileGrid'
import { formatBand, formatDiaryDay } from '../lib/diary'

export function DiaryListPage() {
  const diaries = useQuery({ queryKey: ['diaries'], queryFn: listDiaries })

  return (
    <div className="space-y-5">
      <PageHeader title="英語日記" back={{ to: '/', label: 'ホーム' }} />
      {diaries.isError && <ErrorAlert error={diaries.error} />}
      {diaries.data?.length === 0 && (
        <div className="space-y-2 rounded-2xl bg-line-soft p-4 text-sm text-ink-soft">
          <p className="font-bold">まだ日記がありません</p>
          <p>
            Claude Desktop に英語で日記を書いて「添削して」と頼むと、添削・IELTS
            の評価・お手本と一緒にここに保存されます。使った単語は単語帳にも登録されます。
          </p>
        </div>
      )}
      {diaries.data && diaries.data.length > 0 && (
        <ul className="space-y-3">
          {diaries.data.map((d) => (
            <li key={d.id}>
              <Link
                to={`/diary/${d.id}`}
                className="flex items-start gap-4 rounded-2xl border border-line p-4 hover:bg-line-soft"
              >
                <div className="flex w-14 shrink-0 flex-col items-center rounded-xl bg-accent-soft py-1.5 text-accent-strong">
                  <span className="text-[10px] font-bold tracking-wide">Overall</span>
                  <span className="text-xl font-bold">{formatBand(d.overall_band)}</span>
                </div>
                <div className="min-w-0 flex-1 space-y-1">
                  <p className="text-sm font-bold">{formatDiaryDay(d.written_on)}</p>
                  <p className="truncate font-serif text-[15px] text-ink-soft">{d.excerpt}</p>
                  <p className="text-xs text-muted">
                    直し{d.correction_count}件・単語{d.word_count}語
                  </p>
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
