import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useLocation, useNavigate, useParams } from 'react-router'
import { moveBoardCard } from '../api/study'
import { deleteVocab, explainVocab, getVocab, updateVocab, type VocabUpdate } from '../api/vocab'
import { ExampleList } from '../components/ExampleList'
import { Ipa } from '../components/Ipa'
import { ExplanationCard } from '../components/study/AiExplanation'
import { FROM_STUDY_SUMMARY } from '../components/study/SessionSummary'
import { SpeakButton } from '../components/SpeakButton'
import { TagPicker } from '../components/TagPicker'
import { ErrorAlert, PageHeader } from '../components/TileGrid'
import { CEFR_LABELS } from '../lib/cefr'
import { RECALL_BG, RECALL_LABELS, RECALL_STATES } from '../lib/recall'
import type { RecallState } from '../types/study'
import { CEFR_LEVELS, type Cefr, type VocabDetail } from '../types/vocab'

export function VocabDetailPage() {
  const id = Number(useParams().id)
  const navigate = useNavigate()
  const fromSummary = (useLocation().state as { from?: string } | null)?.from === FROM_STUDY_SUMMARY
  const queryClient = useQueryClient()
  const item = useQuery({ queryKey: ['vocab-item', id], queryFn: () => getVocab(id) })

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ['vocab'] })
    queryClient.invalidateQueries({ queryKey: ['vocab-overview'] })
    queryClient.invalidateQueries({ queryKey: ['study-progress'] })
  }
  const update = useMutation({
    mutationFn: (data: VocabUpdate) => updateVocab(id, data),
    onSuccess: (detail) => {
      queryClient.setQueryData(['vocab-item', id], detail)
      invalidate()
    },
  })
  // Same as dropping the word's card on a board column.
  const moveTo = useMutation({
    mutationFn: (state: RecallState) => moveBoardCard(id, state),
    onMutate: (state) =>
      queryClient.setQueryData<VocabDetail>(['vocab-item', id], (d) =>
        d ? { ...d, recall_state: state } : d,
      ),
    onSettled: () =>
      Promise.all(
        [['vocab-item', id], ['study-board'], ['study-progress'], ['study-overview']].map(
          (queryKey) => queryClient.invalidateQueries({ queryKey }),
        ),
      ),
  })
  // Only on request: a word with no saved explanation costs an AI call.
  const explain = useMutation({
    mutationFn: () => explainVocab(id),
    onSuccess: (made) => {
      const explanation = {
        point: made.point,
        usage: made.usage,
        look_alikes: made.look_alikes,
        related: made.related,
      }
      queryClient.setQueryData<VocabDetail>(['vocab-item', id], (d) =>
        d ? { ...d, explanation } : d,
      )
      queryClient.setQueryData(['word-explanation', id], { ...made, cached: true })
    },
  })
  const remove = useMutation({
    mutationFn: () => deleteVocab(id),
    onSuccess: () => {
      invalidate()
      navigate('/vocab')
    },
  })

  if (item.isError) return <ErrorAlert error={item.error} />
  if (!item.data) return <p className="text-muted">読み込み中…</p>
  const data = item.data

  return (
    <div className="space-y-6">
      <PageHeader
        title=""
        back={
          fromSummary
            ? // Back in history, so the results come back as they were.
              { to: '/study', label: '結果に戻る', onClick: () => navigate(-1) }
            : { to: '/words', label: '単語帳' }
        }
      />
      <header className="-mt-8 space-y-2">
        <div className="flex items-center gap-2">
          <h2 className="font-serif text-4xl font-bold break-words">{data.headword}</h2>
          <SpeakButton text={data.headword} />
        </div>
        <Ipa ipa={data.ipa} className="block text-lg" />
        <p className="text-sm text-muted">{data.kind === 'idiom' ? '熟語・句動詞' : '単語'}</p>
      </header>

      <div className="space-y-1.5">
        <span id="recall-label" className="block text-sm font-bold text-ink-soft">
          学習状況
        </span>
        <div
          role="group"
          aria-labelledby="recall-label"
          className="grid grid-cols-4 gap-1 rounded-2xl bg-line-soft p-1 sm:inline-grid"
        >
          {RECALL_STATES.map((state) => {
            const current = data.recall_state === state
            return (
              <button
                key={state}
                type="button"
                aria-pressed={current}
                onClick={() => !current && moveTo.mutate(state)}
                className={`flex items-center justify-center gap-1 rounded-xl px-1.5 py-2 text-xs whitespace-nowrap transition sm:px-4 sm:text-sm ${
                  current ? 'bg-white font-bold shadow-sm' : 'text-muted hover:text-ink'
                }`}
              >
                <span
                  aria-hidden="true"
                  className={`size-2 shrink-0 rounded-full ${RECALL_BG[state]}`}
                />
                {RECALL_LABELS[state]}
              </button>
            )
          })}
        </div>
        {moveTo.isError && <ErrorAlert error={moveTo.error} />}
      </div>

      <section aria-label="意味" className="space-y-1">
        {data.meanings.length === 0 ? (
          <p className="text-muted">意味はまだ登録されていません。</p>
        ) : (
          <ul className="space-y-1">
            {data.meanings.map((m) => (
              <li key={m.id} className="flex items-baseline gap-2">
                {m.part_of_speech && <span className="text-xs text-muted">{m.part_of_speech}</span>}
                <span className="text-lg">{m.meaning_ja}</span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <ExampleList vocab={data} />

      {data.explanation ? (
        <ExplanationCard explanation={data.explanation} />
      ) : (
        <div className="space-y-2">
          <button
            type="button"
            disabled={explain.isPending}
            onClick={() => explain.mutate()}
            className="w-full rounded-2xl border border-accent/40 px-4 py-3 text-sm font-bold text-accent-strong hover:bg-accent-soft disabled:opacity-60"
          >
            {explain.isPending ? 'AIが解説を書いています…' : 'AIに解説を作ってもらう'}
          </button>
          {explain.isError && <ErrorAlert error={explain.error} />}
        </div>
      )}

      <section className="space-y-2">
        <label className="block space-y-1">
          <span className="text-sm font-bold text-ink-soft">CEFRレベル</span>
          <select
            aria-label="CEFRレベル"
            value={data.cefr ?? ''}
            onChange={(e) => update.mutate({ cefr: (e.target.value || null) as Cefr | null })}
            className="block rounded-full border border-line bg-white px-3 py-1.5 text-sm"
          >
            {CEFR_LEVELS.map((level) => (
              <option key={level} value={level}>
                {level}（{CEFR_LABELS[level]}）
              </option>
            ))}
            <option value="">未判定</option>
          </select>
        </label>
        <div className="space-y-1">
          <span className="text-sm font-bold text-ink-soft">シーン</span>
          <TagPicker
            value={data.tags.map((t) => t.id)}
            onChange={(tagIds) => update.mutate({ tag_ids: tagIds })}
          />
        </div>
        {data.tags.some((t) => t.kind === 'ielts') && (
          <p className="flex flex-wrap items-center gap-2 text-sm">
            <span className="font-bold text-ink-soft">IELTS 話題</span>
            {data.tags
              .filter((t) => t.kind === 'ielts')
              .map((t) => (
                <Link
                  key={t.id}
                  to={`/vocab?tag_id=${t.id}`}
                  className="rounded-full bg-accent-soft px-3 py-1 text-accent-strong hover:underline"
                >
                  {t.name}
                </Link>
              ))}
          </p>
        )}
        {update.isError && <ErrorAlert error={update.error} />}
      </section>

      <button
        type="button"
        onClick={() => {
          if (
            window.confirm(`「${data.headword}」を単語帳から削除しますか？フレーズは残ります。`)
          ) {
            remove.mutate()
          }
        }}
        className="text-sm text-red-700 hover:underline"
      >
        この単語を削除
      </button>
      {remove.isError && <ErrorAlert error={remove.error} />}
    </div>
  )
}
