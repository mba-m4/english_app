import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { lookUpWord } from '../api/ai'
import { addExpressions, createEntry, findDuplicates } from '../api/entries'
import { listVocab } from '../api/vocab'
import { SpeakButton } from '../components/SpeakButton'
import { ErrorAlert, PageHeader } from '../components/TileGrid'
import { WordSearchBox } from '../components/WordSearchBox'
import { sameTextKey } from '../lib/text'
import { wordEntry } from '../lib/wordEntry'
import type { WordDescription } from '../types/ai'
import { CefrBadge } from '../components/CefrBadge'

const RESULT_SIZE = 20

function WordPreview({
  word,
  saving,
  onSave,
}: {
  word: WordDescription
  saving: boolean
  onSave: () => void
}) {
  return (
    <section aria-label="AIの説明" className="space-y-4 rounded-2xl border border-line p-4">
      <div className="flex items-center gap-2">
        <h3 className="font-serif text-3xl font-bold break-words">{word.headword}</h3>
        <SpeakButton text={word.headword} />
        <span className="ml-auto">
          <CefrBadge cefr={word.cefr} />
        </span>
      </div>
      <p className="text-xs text-muted">{word.kind === 'idiom' ? '熟語・句動詞' : '単語'}</p>
      <ul className="space-y-1">
        {word.meanings.map((m) => (
          <li key={m.meaning_ja} className="flex items-baseline gap-2">
            <span className="text-xs text-muted">{m.part_of_speech}</span>
            <span className="text-lg">{m.meaning_ja}</span>
          </li>
        ))}
      </ul>
      {word.explanation && (
        <p className="text-sm leading-relaxed text-ink-soft">{word.explanation}</p>
      )}
      <div className="space-y-2">
        <h4 className="text-xs font-bold text-muted">例文</h4>
        {word.examples.map((e) => (
          <div key={e.english_sentence} className="flex items-start gap-2">
            <SpeakButton text={e.english_sentence} />
            <div className="min-w-0 flex-1">
              <p className="font-serif">{e.english_sentence}</p>
              <p className="text-xs text-muted">{e.japanese_translation}</p>
            </div>
          </div>
        ))}
      </div>
      {word.vocab_id !== null ? (
        <p className="text-sm">
          すでに単語帳にあります。{' '}
          <Link to={`/vocab/${word.vocab_id}`} className="text-accent underline">
            単語帳で見る
          </Link>
        </p>
      ) : (
        <button
          type="button"
          onClick={onSave}
          disabled={saving}
          className="w-full rounded-full bg-accent py-3 font-bold text-white hover:bg-accent-strong disabled:opacity-50"
        >
          {saving ? '保存中…' : '保存'}
        </button>
      )}
    </section>
  )
}

/** Look a word up in the word book; if it is not there, describe it with AI and save it. */
export function SearchPage() {
  const [searchParams] = useSearchParams()
  const q = (searchParams.get('q') ?? '').trim()
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const results = useQuery({
    queryKey: ['vocab', 'search', q],
    queryFn: () => listVocab({ query: q, pageSize: RESULT_SIZE }),
    enabled: q !== '',
  })
  const generate = useMutation({ mutationFn: (text: string) => lookUpWord(text) })
  const save = useMutation({
    mutationFn: async (word: WordDescription) => {
      const entry = wordEntry(word, q)
      // A phrase with the same Japanese can't be saved twice: add the word to it instead.
      const duplicates = await findDuplicates(entry.japanese_text)
      const same = duplicates.find(
        (d) => sameTextKey(d.japanese_text) === sameTextKey(entry.japanese_text),
      )
      if (same) await addExpressions(same.entry_id, entry.expressions ?? [])
      else await createEntry(entry)
      const saved = await listVocab({ query: word.headword, pageSize: RESULT_SIZE })
      return saved.items.find((i) => i.headword === word.headword.toLowerCase())?.id
    },
    onSuccess: (vocabId) => {
      for (const key of ['entries', 'vocab', 'vocab-overview', 'study-board', 'study-progress']) {
        queryClient.invalidateQueries({ queryKey: [key] })
      }
      if (vocabId !== undefined) navigate(`/vocab/${vocabId}`)
    },
  })

  const lower = q.toLowerCase()
  const found = results.data?.items.some(
    (i) => i.headword.toLowerCase() === lower || i.meanings.includes(q),
  )

  return (
    <div className="space-y-5">
      <PageHeader title="単語を調べる" back={{ to: '/words', label: '単語帳' }} />
      <WordSearchBox key={q} initial={q} />

      {results.isError && <ErrorAlert error={results.error} />}
      {results.data && results.data.items.length > 0 && (
        <ul className="divide-y divide-line-soft border-y border-line">
          {results.data.items.map((item) => (
            <li key={item.id}>
              <Link
                to={`/vocab/${item.id}`}
                className="flex items-center gap-3 py-3 hover:text-accent"
              >
                <span className="min-w-0 flex-1">
                  <span className="block font-serif text-lg break-words">{item.headword}</span>
                  <span className="block text-sm text-muted">
                    {item.meanings.length > 0 ? item.meanings.join('・') : '意味は未登録'}
                  </span>
                </span>
                <CefrBadge cefr={item.cefr} />
              </Link>
            </li>
          ))}
        </ul>
      )}

      {results.data && !found && !generate.data && (
        <div className="space-y-3 rounded-2xl bg-paper-dim p-4 text-center">
          <p>「{q}」は単語帳にありません</p>
          <button
            type="button"
            onClick={() => generate.mutate(q)}
            disabled={generate.isPending}
            className="rounded-full bg-accent px-6 py-2.5 font-bold text-white hover:bg-accent-strong disabled:opacity-50"
          >
            {generate.isPending ? '生成中…' : 'AIで生成'}
          </button>
        </div>
      )}

      {generate.error && <ErrorAlert error={generate.error} />}
      {save.error && <ErrorAlert error={save.error} />}
      {generate.data && (
        <WordPreview
          word={generate.data}
          saving={save.isPending}
          onSave={() => save.mutate(generate.data)}
        />
      )}
    </div>
  )
}
