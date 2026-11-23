import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import {
  createConversation,
  deleteConversation,
  dismissCandidate,
  getConversation,
  listConversations,
  registerCandidate,
  sendMessage,
} from '../api/chat'
import { CefrBadge } from '../components/CefrBadge'
import { CheckIcon, PlusIcon, SendIcon, TrashIcon } from '../components/icons'
import { ErrorAlert } from '../components/TileGrid'
import type { ChatMessage, Conversation, WordCandidate } from '../types/chat'

const LIST_KEY = ['chat-conversations']

/** What the 単語カードを作る button says to the AI, as if typed. */
export const CARDS_REQUEST = 'この会話に出てきた大事な単語を、登録候補カードにまとめて'
const threadKey = (id: number) => ['chat', id]

/** "2026-11-23T01:00:00" (UTC from the server) → "11/23" in local time. */
function monthDay(iso: string): string {
  const date = new Date(iso.endsWith('Z') ? iso : `${iso}Z`)
  return `${date.getMonth() + 1}/${date.getDate()}`
}

function replaceCandidate(queryClient: QueryClient, conversationId: number, next: WordCandidate) {
  queryClient.setQueryData<Conversation>(threadKey(conversationId), (c) =>
    c
      ? {
          ...c,
          messages: c.messages.map((m) => ({
            ...m,
            candidates: m.candidates.map((x) => (x.id === next.id ? next : x)),
          })),
        }
      : c,
  )
}

function ConversationList({ activeId }: { activeId: number | null }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const list = useQuery({ queryKey: LIST_KEY, queryFn: listConversations })
  const create = useMutation({
    mutationFn: createConversation,
    onSuccess: (conversation) => {
      queryClient.setQueryData(threadKey(conversation.id), conversation)
      queryClient.invalidateQueries({ queryKey: LIST_KEY })
      navigate(`/chat/${conversation.id}`)
    },
  })

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">AIと話す</h1>
        <button
          type="button"
          onClick={() => create.mutate()}
          disabled={create.isPending}
          className="flex items-center gap-1 rounded-full bg-accent px-4 py-2 text-sm font-bold text-white hover:bg-accent-strong disabled:opacity-50"
        >
          <PlusIcon className="size-4" />
          新しい会話
        </button>
      </div>
      {create.isError && <ErrorAlert error={create.error} />}
      {list.isError && <ErrorAlert error={list.error} />}
      {list.data && list.data.length === 0 && (
        <p className="rounded-2xl bg-paper-dim px-4 py-6 text-sm text-muted">
          まだ会話がありません。言いたいことを日本語で話しかけると、英語での言い方を一緒に考えます。気になった単語は「登録して」と頼むと単語帳に入れられます。
        </p>
      )}
      <nav aria-label="会話の一覧">
        <ul className="divide-y divide-line-soft">
          {list.data?.map((c) => (
            <li key={c.id}>
              <Link
                to={`/chat/${c.id}`}
                aria-current={c.id === activeId ? 'page' : undefined}
                className={`flex items-baseline gap-3 rounded-xl px-3 py-3 hover:bg-paper-dim ${
                  c.id === activeId ? 'bg-accent-soft font-bold' : ''
                }`}
              >
                <span className="min-w-0 flex-1 truncate">{c.title}</span>
                <span className="shrink-0 text-xs text-muted tabular-nums">
                  {monthDay(c.updated_at)}
                </span>
              </Link>
            </li>
          ))}
        </ul>
      </nav>
    </div>
  )
}

function CandidateCard({
  candidate,
  conversationId,
}: {
  candidate: WordCandidate
  conversationId: number
}) {
  const queryClient = useQueryClient()
  const onDone = (next: WordCandidate) => replaceCandidate(queryClient, conversationId, next)
  const register = useMutation({
    mutationFn: () => registerCandidate(candidate.id),
    onSuccess: onDone,
  })
  const dismiss = useMutation({
    mutationFn: () => dismissCandidate(candidate.id),
    onSuccess: onDone,
  })
  const busy = register.isPending || dismiss.isPending

  return (
    <article
      aria-label={candidate.headword}
      className={`space-y-2 rounded-2xl border border-line bg-white p-3.5 ${
        candidate.status === 'dismissed' ? 'opacity-50' : ''
      }`}
    >
      <div className="flex items-start gap-2">
        <div className="min-w-0 flex-1">
          <p className="font-serif text-lg break-words">{candidate.headword}</p>
          <p className="text-sm">
            {candidate.part_of_speech && (
              <span className="mr-1.5 text-xs text-muted">{candidate.part_of_speech}</span>
            )}
            {candidate.meaning_ja}
          </p>
        </div>
        <CefrBadge cefr={candidate.cefr} />
      </div>
      {candidate.example_sentence && (
        <div className="border-l-2 border-accent-soft pl-3 text-sm">
          <p className="font-serif italic">{candidate.example_sentence}</p>
          <p className="text-muted">{candidate.example_translation}</p>
        </div>
      )}
      <div className="flex items-center gap-2 pt-1">
        {candidate.status === 'pending' && (
          <>
            <button
              type="button"
              onClick={() => register.mutate()}
              disabled={busy}
              className="rounded-full bg-accent px-4 py-1.5 text-sm font-bold text-white hover:bg-accent-strong disabled:opacity-50"
            >
              登録
            </button>
            <button
              type="button"
              onClick={() => dismiss.mutate()}
              disabled={busy}
              className="rounded-full px-3 py-1.5 text-sm text-muted hover:bg-line-soft hover:text-ink disabled:opacity-50"
            >
              いらない
            </button>
          </>
        )}
        {candidate.status === 'registered' && candidate.vocab_id !== null && (
          <Link
            to={`/vocab/${candidate.vocab_id}`}
            className="flex items-center gap-1 text-sm font-bold text-accent hover:underline"
          >
            <CheckIcon className="size-4" />
            登録済み
          </Link>
        )}
        {candidate.status === 'dismissed' && <span className="text-sm text-muted">見送り</span>}
      </div>
      {(register.isError || dismiss.isError) && (
        <ErrorAlert error={register.error ?? dismiss.error} />
      )}
    </article>
  )
}

function Candidates({ message, conversationId }: { message: ChatMessage; conversationId: number }) {
  const queryClient = useQueryClient()
  const pending = message.candidates.filter((c) => c.status === 'pending')
  // One at a time: the database is SQLite.
  const registerAll = useMutation({
    mutationFn: async () => {
      for (const c of pending) {
        replaceCandidate(queryClient, conversationId, await registerCandidate(c.id))
      }
    },
  })
  return (
    <div className="space-y-2">
      <div className="grid gap-2 sm:grid-cols-2">
        {message.candidates.map((c) => (
          <CandidateCard key={c.id} candidate={c} conversationId={conversationId} />
        ))}
      </div>
      {pending.length >= 2 && (
        <button
          type="button"
          onClick={() => registerAll.mutate()}
          disabled={registerAll.isPending}
          className="rounded-full border border-accent px-4 py-1.5 text-sm font-bold text-accent hover:bg-accent-soft disabled:opacity-50"
        >
          すべて登録（{pending.length}語）
        </button>
      )}
      {registerAll.isError && <ErrorAlert error={registerAll.error} />}
    </div>
  )
}

function Message({ message, conversationId }: { message: ChatMessage; conversationId: number }) {
  if (message.role === 'user') {
    return (
      <div className="flex justify-end">
        <p className="max-w-[85%] rounded-2xl rounded-br-md bg-accent-soft px-4 py-2.5 whitespace-pre-wrap">
          {message.content}
        </p>
      </div>
    )
  }
  return (
    <div className="space-y-3">
      {message.content && <p className="leading-relaxed whitespace-pre-wrap">{message.content}</p>}
      {message.candidates.length > 0 && (
        <Candidates message={message} conversationId={conversationId} />
      )}
    </div>
  )
}

function Thread({ id }: { id: number }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const conversation = useQuery({ queryKey: threadKey(id), queryFn: () => getConversation(id) })
  const [draft, setDraft] = useState('')
  const end = useRef<HTMLDivElement>(null)

  const send = useMutation({
    mutationFn: (text: string) => sendMessage(id, text),
    onMutate: () => setDraft(''),
    onSuccess: (messages) => {
      queryClient.setQueryData<Conversation>(threadKey(id), (c) =>
        c ? { ...c, messages: [...c.messages, ...messages] } : c,
      )
      queryClient.invalidateQueries({ queryKey: LIST_KEY })
    },
    // Give the text back so nothing typed is lost.
    onError: (_error, text) => setDraft((d) => d || text),
  })
  const remove = useMutation({
    mutationFn: () => deleteConversation(id),
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: threadKey(id) })
      queryClient.invalidateQueries({ queryKey: LIST_KEY })
      navigate('/chat')
    },
  })

  const count = conversation.data?.messages.length ?? 0
  useEffect(() => {
    end.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' })
  }, [count, send.isPending])

  const submit = () => {
    const text = draft.trim()
    if (text && !send.isPending) send.mutate(text)
  }
  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    // Enter sends; Shift+Enter is a new line; Enter that confirms Japanese input does neither.
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault()
      submit()
    }
  }

  if (conversation.isError) return <ErrorAlert error={conversation.error} />
  const data = conversation.data

  return (
    // Fills the screen above the bottom tabs, so the input sits at the bottom.
    <div className="flex min-h-[calc(100dvh-8.5rem)] flex-col">
      <div className="flex items-center gap-3 border-b border-line-soft pb-3">
        <Link to="/chat" className="text-sm text-accent hover:underline lg:hidden">
          ← 会話一覧
        </Link>
        <h2 className="min-w-0 flex-1 truncate font-bold">{data?.title ?? ''}</h2>
        <button
          type="button"
          aria-label="この会話を削除"
          onClick={() => {
            if (window.confirm('この会話を削除しますか？登録した単語は単語帳に残ります。')) {
              remove.mutate()
            }
          }}
          className="grid size-9 place-items-center rounded-full text-muted hover:bg-line-soft hover:text-ink"
        >
          <TrashIcon className="size-5" />
        </button>
      </div>
      {remove.isError && <ErrorAlert error={remove.error} />}

      <div className="flex-1 space-y-6 py-5">
        {!data && <p className="text-muted">読み込み中…</p>}
        {data && data.messages.length === 0 && !send.isPending && (
          <div className="space-y-2 rounded-2xl bg-paper-dim px-4 py-5 text-sm text-muted">
            <p>日本語でも英語でも、言いたいことを話しかけてください。たとえば：</p>
            <ul className="list-inside list-disc space-y-1">
              <li>「明日の仕事まじだるい」って英語でなんて言う？</li>
              <li>freak out ってどういう意味？</li>
              <li>今日出てきた大事な単語をまとめて登録して</li>
            </ul>
          </div>
        )}
        {data?.messages.map((m) => (
          <Message key={m.id} message={m} conversationId={id} />
        ))}
        {send.isPending && (
          <>
            <div className="flex justify-end">
              <p className="max-w-[85%] rounded-2xl rounded-br-md bg-accent-soft px-4 py-2.5 whitespace-pre-wrap">
                {send.variables}
              </p>
            </div>
            <p role="status" className="animate-pulse text-sm text-muted">
              考え中…
            </p>
          </>
        )}
        {send.isError && <ErrorAlert error={send.error} />}
        <div ref={end} />
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault()
          submit()
        }}
        className="sticky -mx-5 bg-white/95 px-5 pt-2 pb-3 backdrop-blur"
        style={{ bottom: 'calc(4rem + env(safe-area-inset-bottom))' }}
      >
        {count > 0 && !send.isPending && (
          <div className="mb-2 flex">
            <button
              type="button"
              onClick={() => send.mutate(CARDS_REQUEST)}
              className="flex items-center gap-1.5 rounded-full border border-accent bg-white px-3.5 py-1.5 text-sm font-bold text-accent hover:bg-accent-soft"
            >
              <PlusIcon className="size-4" />
              単語カードを作る
            </button>
          </div>
        )}
        <div className="flex items-end gap-2 rounded-3xl border border-line bg-white p-2 focus-within:border-accent">
          <textarea
            aria-label="メッセージ"
            rows={1}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={onKeyDown}
            placeholder="話しかける（Shift+Enterで改行）"
            // 16px text so iPhone Safari doesn't zoom in; grows with the text up to ~6 lines.
            className="field-sizing-content max-h-40 min-h-10 flex-1 resize-none bg-transparent px-3 py-2 text-base outline-none placeholder:text-muted"
          />
          <button
            type="submit"
            aria-label="送信"
            disabled={!draft.trim() || send.isPending}
            className="grid size-10 shrink-0 place-items-center rounded-full bg-accent text-white hover:bg-accent-strong disabled:bg-line disabled:text-muted"
          >
            <SendIcon className="size-5" />
          </button>
        </div>
      </form>
    </div>
  )
}

/**
 * Conversations with the AI, like the Claude app: the list on the left (its own page on a
 * phone) and the open conversation on the right.
 */
export function ChatPage() {
  const param = useParams().id
  const id = param ? Number(param) : null
  return (
    <div className="lg:grid lg:grid-cols-[17rem_1fr] lg:items-start lg:gap-8">
      <aside className={`${id === null ? '' : 'hidden'} lg:sticky lg:top-6 lg:block`}>
        <ConversationList activeId={id} />
      </aside>
      <section className={id === null ? 'hidden lg:block' : ''}>
        {id === null ? (
          <p className="rounded-2xl bg-paper-dim px-4 py-10 text-center text-muted">
            左の一覧から会話を選ぶか、「新しい会話」で始めましょう。
          </p>
        ) : (
          <Thread key={id} id={id} />
        )}
      </section>
    </div>
  )
}
