import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import { listPrompts, submitEssay } from '../api/ielts'
import { ErrorAlert, PageHeader } from '../components/TileGrid'
import { ESSAY_TYPE_LABELS, formatClock, isIeltsPart, PARTS, wordCount } from '../lib/ielts'
import type { WritingPart } from '../types/ielts'

const draftKey = (promptId: number) => `ielts-draft-${promptId}`

/** Seconds since the page opened, ticking once a second. */
function useElapsed(): number {
  const [elapsed, setElapsed] = useState(0)
  useEffect(() => {
    const startedAt = Date.now()
    const timer = setInterval(() => setElapsed(Math.floor((Date.now() - startedAt) / 1000)), 1000)
    return () => clearInterval(timer)
  }, [])
  return elapsed
}

/** Write an answer to one prompt as in the exam: the clock running, words counted. */
export function EssayWritePage() {
  const params = useParams()
  const part = (isIeltsPart(params.part) ? params.part : 'writing_task2') as WritingPart
  const promptId = Number(params.promptId)
  const info = PARTS[part]
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const prompts = useQuery({ queryKey: ['ielts-prompts', part], queryFn: () => listPrompts(part) })
  const prompt = prompts.data?.find((p) => p.id === promptId)
  const [text, setText] = useState(() => localStorage.getItem(draftKey(promptId)) ?? '')
  const elapsed = useElapsed()
  const remaining = (info.minutes ?? 40) * 60 - elapsed
  const words = wordCount(text)
  const minWords = info.minWords ?? 0

  const submit = useMutation({
    mutationFn: () => submitEssay({ prompt_id: promptId, text, seconds_spent: elapsed }),
    onSuccess: (essay) => {
      localStorage.removeItem(draftKey(promptId))
      queryClient.invalidateQueries({ queryKey: ['ielts-essays'] })
      queryClient.invalidateQueries({ queryKey: ['ielts-prompts'] })
      navigate(`/ielts/essays/${essay.id}`, { replace: true })
    },
  })

  const write = (value: string) => {
    setText(value)
    localStorage.setItem(draftKey(promptId), value)
  }
  const handIn = () => {
    const question =
      words < minWords
        ? `${minWords}語に足りません（今${words}語）。このまま提出しますか？`
        : '提出しますか？提出したあとは書き直せません。'
    if (window.confirm(question)) submit.mutate()
  }

  if (prompts.isError) return <ErrorAlert error={prompts.error} />
  if (!prompts.data) return <p className="text-muted">読み込み中…</p>
  if (!prompt) return <ErrorAlert error={new Error('指定されたお題が見つかりません')} />

  return (
    <div className="space-y-4">
      <PageHeader title="エッセイを書く" back={{ to: `/ielts/${part}`, label: info.label }} />
      <section aria-label="お題" className="space-y-2 rounded-2xl bg-line-soft p-4">
        {prompt.essay_type && (
          <span className="inline-block rounded-full bg-white px-2 py-0.5 text-[11px] font-bold text-accent-strong">
            {ESSAY_TYPE_LABELS[prompt.essay_type] ?? prompt.essay_type}
          </span>
        )}
        <p className="font-serif whitespace-pre-wrap">{prompt.prompt}</p>
      </section>

      <div className="sticky top-0 z-10 flex items-center justify-between bg-white py-2 text-sm">
        <span
          role="timer"
          className={`font-bold tabular-nums ${remaining < 0 ? 'text-red-700' : 'text-ink-soft'}`}
        >
          {remaining < 0 ? `超過 ${formatClock(remaining)}` : `残り ${formatClock(remaining)}`}
        </span>
        <span
          role="status"
          aria-label="語数"
          className={`font-bold tabular-nums ${words >= minWords ? 'text-accent-strong' : 'text-muted'}`}
        >
          {words} / {minWords}語
        </span>
      </div>

      <textarea
        aria-label="エッセイ"
        value={text}
        onChange={(e) => write(e.target.value)}
        // The exam has no spell checker either.
        spellCheck={false}
        autoCorrect="off"
        autoCapitalize="sentences"
        rows={18}
        placeholder="ここに英語で書きます（下書きは自動で保存されます）"
        className="w-full rounded-2xl border border-line p-4 font-serif text-[17px] leading-relaxed focus:border-accent focus:outline-none"
      />
      {submit.isError && <ErrorAlert error={submit.error} />}
      <button
        type="button"
        disabled={text.trim() === '' || submit.isPending}
        onClick={handIn}
        className="w-full rounded-full bg-ink py-3.5 text-[15px] font-bold text-white hover:bg-ink-soft disabled:opacity-40"
      >
        提出する
      </button>
      <p className="text-xs text-muted">
        提出したら Claude Desktop で「エッセイを採点して」と頼むと、採点結果がアプリに届きます。
      </p>
    </div>
  )
}
