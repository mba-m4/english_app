import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate, useParams } from 'react-router'
import { deleteEssay, getEssay } from '../api/ielts'
import { ErrorAlert, PageHeader } from '../components/TileGrid'
import { Section, WritingFeedback } from '../components/writing/WritingFeedback'
import { PARTS } from '../lib/ielts'

export function EssayPage() {
  const id = Number(useParams().id)
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const essay = useQuery({ queryKey: ['ielts-essay', id], queryFn: () => getEssay(id) })
  const remove = useMutation({
    mutationFn: () => deleteEssay(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['ielts-essays'] })
      queryClient.invalidateQueries({ queryKey: ['ielts-prompts'] })
      navigate(`/ielts/${essay.data?.part ?? 'writing_task2'}`)
    },
  })

  if (essay.isError) return <ErrorAlert error={essay.error} />
  if (!essay.data) return <p className="text-muted">読み込み中…</p>
  const data = essay.data
  const info = PARTS[data.part]
  const minutes = data.seconds_spent === null ? '' : `・${Math.round(data.seconds_spent / 60)}分`

  return (
    <div className="space-y-8">
      <div className="space-y-1">
        <PageHeader title={info.label} back={{ to: `/ielts/${data.part}`, label: info.label }} />
        <p className="text-sm text-muted">
          {data.word_count}語{minutes}
        </p>
      </div>
      <section aria-label="お題" className="rounded-2xl bg-line-soft p-4">
        <p className="font-serif whitespace-pre-wrap">{data.prompt}</p>
      </section>

      {data.feedback ? (
        <WritingFeedback
          originalTitle="エッセイ"
          original={data.text}
          feedback={data.feedback}
          words={data.words}
        />
      ) : (
        <>
          <p
            role="status"
            className="rounded-2xl border border-accent/40 bg-accent-soft/40 p-4 text-sm"
          >
            <span className="font-bold">採点待ち</span>：Claude Desktop
            で「エッセイを採点して」と頼むと、採点結果がここに表示されます。
          </p>
          <Section title="エッセイ">
            <p className="font-serif text-[17px] leading-relaxed whitespace-pre-wrap">
              {data.text}
            </p>
          </Section>
        </>
      )}

      <button
        type="button"
        onClick={() => {
          if (window.confirm('このエッセイを削除しますか？（単語帳の単語は残ります）')) {
            remove.mutate()
          }
        }}
        className="text-sm text-red-700 hover:underline"
      >
        このエッセイを削除
      </button>
      {remove.isError && <ErrorAlert error={remove.error} />}
    </div>
  )
}
