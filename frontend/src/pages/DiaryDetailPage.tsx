import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from 'react-router'
import { deleteDiary, getDiary } from '../api/diary'
import { ErrorAlert } from '../components/TileGrid'
import { WritingFeedback } from '../components/writing/WritingFeedback'
import { formatDiaryDate } from '../lib/diary'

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

      <WritingFeedback
        originalTitle="日記"
        original={data.original_text}
        feedback={data}
        words={data.words}
      />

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
