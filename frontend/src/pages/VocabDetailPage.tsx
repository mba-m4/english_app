import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from 'react-router'
import { deleteVocab, getVocab, updateVocab, type VocabUpdate } from '../api/vocab'
import { SpeakButton } from '../components/SpeakButton'
import { TagPicker } from '../components/TagPicker'
import { ErrorAlert, PageHeader } from '../components/TileGrid'
import { CEFR_LABELS } from '../lib/cefr'
import { CEFR_LEVELS, type Cefr } from '../types/vocab'

export function VocabDetailPage() {
  const id = Number(useParams().id)
  const navigate = useNavigate()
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
      <PageHeader title="" back={{ to: '/', label: 'ホーム' }} />
      <header className="-mt-8 space-y-2">
        <div className="flex items-center gap-2">
          <h2 className="font-serif text-4xl font-bold break-words">{data.headword}</h2>
          <SpeakButton text={data.headword} />
        </div>
        <p className="text-sm text-muted">{data.kind === 'idiom' ? '熟語・句動詞' : '単語'}</p>
      </header>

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

      <section aria-label="調べたフレーズ" className="space-y-2">
        <h3 className="text-sm font-bold text-ink-soft">調べたフレーズ</h3>
        <ul className="divide-y divide-line-soft border-y border-line">
          {data.occurrences.map((o) => (
            <li key={o.expression_id}>
              <Link to={`/entries/${o.entry_id}`} className="block py-3 hover:text-accent">
                <span className="block font-serif text-base break-words">{o.english_text}</span>
                <span className="block text-sm text-muted">
                  <span aria-hidden="true">「</span>
                  {o.japanese_text}
                  <span aria-hidden="true">」</span>
                  {o.meaning_ja && <span className="ml-2">… {o.meaning_ja}</span>}
                </span>
              </Link>
              {o.examples.map((e) => (
                <div key={e.english_sentence} className="mb-3 flex items-start gap-2 pl-3">
                  <SpeakButton text={e.english_sentence} />
                  <div className="min-w-0 flex-1 border-l-2 border-accent-soft pl-3 text-sm">
                    <p className="font-serif italic">{e.english_sentence}</p>
                    <p className="text-muted">{e.japanese_translation}</p>
                  </div>
                </div>
              ))}
            </li>
          ))}
        </ul>
      </section>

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
