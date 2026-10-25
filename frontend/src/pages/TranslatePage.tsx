import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { suggestExpressions } from '../api/ai'
import { addExpressions, createEntry, findDuplicates, listEntries } from '../api/entries'
import { DuplicateDialog } from '../components/DuplicateDialog'
import { CloseIcon } from '../components/icons'
import { SpeakButton } from '../components/SpeakButton'
import { SuggestionList } from '../components/SuggestionList'
import { TagPicker } from '../components/TagPicker'
import { ErrorAlert, PageHeader } from '../components/TileGrid'
import { fromSuggestion } from '../lib/suggestions'
import type { SourceLang } from '../types/ai'
import type { EntryCreate, ExpressionCreate, SimilarEntry } from '../types/entry'

const HISTORY_SIZE = 10

/** The text as one English word ("Reservation." → "Reservation"), or undefined. */
function singleWord(text: string | undefined): string | undefined {
  const word = text?.trim().replace(/[.!?,]+$/, '')
  return word && /^[A-Za-z][A-Za-z'-]*$/.test(word) ? word : undefined
}

const DIRECTIONS: { value: SourceLang | undefined; label: string }[] = [
  { value: undefined, label: '自動' },
  { value: 'ja', label: '日本語 → 英語' },
  { value: 'en', label: '英語 → 日本語' },
]

function TranslationHistory() {
  const history = useQuery({
    queryKey: ['entries', 'history'],
    queryFn: () => listEntries({ sort: 'newest', pageSize: HISTORY_SIZE }),
  })
  return (
    <section aria-label="翻訳の履歴" className="space-y-2 pt-4">
      <div className="flex items-baseline justify-between">
        <h3 className="text-sm font-bold text-ink-soft">翻訳の履歴</h3>
        <Link to="/entries" className="text-sm text-accent hover:underline">
          すべて見る
        </Link>
      </div>
      {history.data && history.data.items.length === 0 && (
        <p className="text-sm text-muted">まだ翻訳していません。</p>
      )}
      <ul className="divide-y divide-line-soft border-y border-line">
        {history.data?.items.map((entry) => (
          <li key={entry.id}>
            <Link to={`/entries/${entry.id}`} className="block py-3 hover:text-accent">
              <span className="block break-words">{entry.japanese_text}</span>
              {entry.first_expression && (
                <span className="block font-serif text-sm break-words text-muted">
                  {entry.first_expression}
                </span>
              )}
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}

/** Translator-style page: Japanese or English in, English expressions out, then save. */
export function TranslatePage() {
  const queryClient = useQueryClient()
  const [text, setText] = useState('')
  // undefined: let the server guess from the text.
  const [sourceLang, setSourceLang] = useState<SourceLang>()
  const [missingText, setMissingText] = useState(false)
  const [tagIds, setTagIds] = useState<number[]>([])
  const [pending, setPending] = useState<{ entry: EntryCreate; duplicates: SimilarEntry[] }>()
  const [savedId, setSavedId] = useState<number>()

  const generate = useMutation({
    mutationFn: ({ input, lang }: { input: string; lang?: SourceLang }) =>
      suggestExpressions(input, lang),
    onMutate: () => setSavedId(undefined),
    // Preselect the AI's scenes; the picker still lets the user change them.
    onSuccess: (data) => setTagIds(data.suggested_tag_ids),
  })
  const onSaved = (entryId: number) => {
    for (const key of ['entries', 'vocab', 'vocab-overview']) {
      queryClient.invalidateQueries({ queryKey: [key] })
    }
    setSavedId(entryId)
  }
  const checkDuplicates = useMutation({ mutationFn: (t: string) => findDuplicates(t) })
  const create = useMutation({
    mutationFn: (data: EntryCreate) => createEntry(data),
    onSuccess: (entry) => onSaved(entry.id),
  })
  const merge = useMutation({
    mutationFn: ({ entryId, expressions }: { entryId: number; expressions: ExpressionCreate[] }) =>
      addExpressions(entryId, expressions),
    onSuccess: (entry) => onSaved(entry.id),
  })

  const submitGenerate = (e: { preventDefault: () => void }) => {
    e.preventDefault()
    const input = text.trim()
    setMissingText(!input)
    if (input) generate.mutate({ input, lang: sourceLang })
  }

  const save = async () => {
    const result = generate.data
    if (!result) return
    const entry: EntryCreate = {
      type: 'phrase',
      japanese_text: result.japanese_text,
      note: null,
      tag_ids: tagIds,
      expressions: result.expressions.map(fromSuggestion),
    }
    let duplicates: SimilarEntry[]
    try {
      duplicates = await checkDuplicates.mutateAsync(result.japanese_text)
    } catch {
      return // shown via checkDuplicates.error
    }
    if (duplicates.length > 0) setPending({ entry, duplicates })
    else create.mutate(entry)
  }

  const result = generate.data
  const inputWasEnglish = result !== undefined && result.japanese_text !== generate.variables?.input
  // Japanese input: the first English expression is the translation, the rest are
  // alternatives. English input: the Japanese is the translation, every expression an
  // alternative way to say it.
  const mainText =
    result && (inputWasEnglish ? result.japanese_text : result.expressions[0]?.english_text)
  const others = result ? (inputWasEnglish ? result.expressions : result.expressions.slice(1)) : []
  // Only an automatic run says what it guessed; a chosen direction is already on screen.
  const detected =
    result && !generate.variables?.lang
      ? `検出: ${inputWasEnglish ? '英語 → 日本語' : '日本語 → 英語'}`
      : undefined
  const error = generate.error ?? checkDuplicates.error ?? create.error ?? merge.error
  // A single word reads better as a dictionary entry than as a phrase.
  const word = singleWord(inputWasEnglish ? generate.variables?.input : mainText)

  return (
    <div className="space-y-5">
      <PageHeader title="翻訳" back={{ to: '/', label: 'ホーム' }} />

      <form onSubmit={submitGenerate} noValidate>
        <div className="overflow-hidden rounded-2xl border border-line">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-line bg-white px-3 py-2">
            <div role="radiogroup" aria-label="翻訳の方向" className="flex gap-1">
              {DIRECTIONS.map((d) => (
                <button
                  key={d.label}
                  type="button"
                  role="radio"
                  aria-checked={sourceLang === d.value}
                  onClick={() => setSourceLang(d.value)}
                  className={`rounded-full px-3 py-1 text-sm ${
                    sourceLang === d.value
                      ? 'bg-accent-soft font-bold text-accent-strong'
                      : 'text-muted hover:bg-line-soft'
                  }`}
                >
                  {d.label}
                </button>
              ))}
            </div>
            {detected && <span className="text-xs text-muted">{detected}</span>}
          </div>
          <div className="grid md:grid-cols-2">
            <div className="flex min-h-44 flex-col bg-white">
              <textarea
                aria-label="翻訳する文"
                placeholder="日本語か英語を入力"
                rows={4}
                value={text}
                onChange={(e) => setText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) submitGenerate(e)
                }}
                className="flex-1 resize-none bg-transparent px-4 py-3 text-xl focus:outline-none"
              />
              <div className="flex items-center gap-2 px-3 pb-3">
                {text && (
                  <button
                    type="button"
                    aria-label="入力を消す"
                    onClick={() => setText('')}
                    className="flex size-9 items-center justify-center rounded-full text-muted hover:bg-line-soft"
                  >
                    <CloseIcon width={18} height={18} />
                  </button>
                )}
                <span className="text-xs text-muted tabular-nums">{text.length} / 500</span>
                <button
                  type="submit"
                  disabled={generate.isPending}
                  className="ml-auto rounded-full bg-accent px-6 py-2 font-bold text-white hover:bg-accent-strong disabled:opacity-50"
                >
                  {generate.isPending ? '生成中…' : '生成'}
                </button>
              </div>
            </div>
            <section
              aria-label="翻訳結果"
              className="min-h-44 border-t border-line bg-paper-dim px-4 py-3 md:border-t-0 md:border-l"
            >
              {generate.isPending ? (
                <p className="text-xl text-muted">生成中…</p>
              ) : mainText ? (
                <div className="flex items-start gap-2">
                  <p
                    className={`flex-1 text-xl break-words ${inputWasEnglish ? '' : 'font-serif'}`}
                  >
                    {mainText}
                  </p>
                  {!inputWasEnglish && <SpeakButton text={mainText} />}
                </div>
              ) : (
                <p className="text-xl text-muted">翻訳</p>
              )}
            </section>
          </div>
        </div>
        {missingText && <p className="mt-2 text-sm text-red-700">日本語か英語を入力してください</p>}
      </form>

      {error && <ErrorAlert error={error} />}

      {result && (
        <>
          {result.duplicate_candidates.length > 0 && (
            <div role="status" className="rounded-xl bg-amber-50 px-3 py-2 text-sm text-amber-900">
              すでに似た登録があります:{' '}
              {result.duplicate_candidates.map((c, i) => (
                <span key={c.entry_id}>
                  {i > 0 && '、'}
                  <Link to={`/entries/${c.entry_id}`} className="underline">
                    {c.japanese_text}
                  </Link>
                </span>
              ))}
            </div>
          )}

          {word && (
            <div className="flex items-center gap-3 rounded-xl bg-paper-dim px-4 py-3 text-sm">
              <span className="flex-1 text-ink-soft">
                1語なので、単語として意味と例文を見られます
              </span>
              <Link
                to={`/search?q=${encodeURIComponent(word)}`}
                className="shrink-0 font-bold text-accent hover:underline"
              >
                「{word}」を辞書で調べる
              </Link>
            </div>
          )}

          {others.length > 0 && (
            <section aria-label="ほかの言い方" className="space-y-2">
              <h3 className="text-sm font-bold text-ink-soft">
                {inputWasEnglish ? '英語の言い方' : 'ほかの言い方'}
              </h3>
              <SuggestionList suggestions={others} />
            </section>
          )}

          <fieldset className="space-y-1">
            <legend className="text-sm font-bold text-ink-soft">シーン</legend>
            <TagPicker value={tagIds} onChange={setTagIds} />
          </fieldset>

          {savedId === undefined ? (
            <button
              type="button"
              onClick={save}
              disabled={checkDuplicates.isPending || create.isPending || merge.isPending}
              className="w-full rounded-full border border-ink py-3 font-bold hover:bg-line-soft disabled:opacity-50"
            >
              単語帳に保存
            </button>
          ) : (
            <div
              role="status"
              aria-label="保存しました"
              className="space-y-1 rounded-xl bg-accent-soft px-4 py-3 text-sm"
            >
              <p className="font-bold text-accent-strong">
                保存しました。使われている単語と熟語を単語帳に追加しました。
              </p>
              <Link to={`/entries/${savedId}`} className="text-accent underline">
                保存したフレーズを見る
              </Link>
            </div>
          )}
        </>
      )}

      <TranslationHistory />

      {pending && (
        <DuplicateDialog
          japaneseText={pending.entry.japanese_text}
          candidates={pending.duplicates}
          busy={create.isPending || merge.isPending}
          onMerge={(entryId) => {
            merge.mutate({ entryId, expressions: pending.entry.expressions ?? [] })
            setPending(undefined)
          }}
          onCreateSeparately={() => {
            create.mutate(pending.entry)
            setPending(undefined)
          }}
          onCancel={() => setPending(undefined)}
        />
      )}
    </div>
  )
}
