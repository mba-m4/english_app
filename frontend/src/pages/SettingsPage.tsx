import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'
import { backupUrl, checkApiKey, getSettings, updateSettings } from '../api/settings'
import { PlusIcon } from '../components/icons'
import { ErrorAlert, PageHeader } from '../components/TileGrid'
import { WordbookSection } from '../components/WordbookSection'
import type {
  AiModelOption,
  ApiKeyStatus,
  AppSettings,
  AutoExplanation,
  DailyMinutes,
  SettingsUpdate,
} from '../types/settings'

/** Saves a change and puts the saved settings in the cache. */
function useSaveSettings() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (data: SettingsUpdate) => updateSettings(data),
    onSuccess: (saved) => {
      queryClient.setQueryData(['settings'], saved)
      queryClient.invalidateQueries({ queryKey: ['study-overview'] })
    },
  })
}

const AUTO_EXPLANATION_OPTIONS: { value: AutoExplanation; label: string; detail: string }[] = [
  { value: 'always', label: '常に生成', detail: '正解した問題でも、回答後に解説を表示' },
  {
    value: 'missed',
    label: '間違えた問題だけ生成',
    detail: '間違えた・わからなかった問題だけ自動で表示。正解はボタンで',
  },
  { value: 'never', label: '生成しない', detail: '「AIの解説を見る」を押したときだけ表示' },
]

const DAILY_MINUTES: { value: DailyMinutes; detail: string }[] = [
  { value: 15, detail: '単語・文法の復習・講義1つ。平日の英作文はなし' },
  { value: 30, detail: '＋月水金は英語日記' },
  { value: 60, detail: '単語・講義を倍に、火木は IELTS Task 2' },
]

/** Minutes a day, which sizes today's menu on the home screen. */
function DailyMinutesPicker({ value }: { value: DailyMinutes }) {
  const save = useSaveSettings()
  return (
    <div className="space-y-1.5">
      <span id="daily-minutes-label" className="block text-sm font-bold text-ink-soft">
        1日の学習時間
      </span>
      <div
        role="radiogroup"
        aria-labelledby="daily-minutes-label"
        className="divide-y divide-line-soft rounded-2xl border border-line"
      >
        {DAILY_MINUTES.map((option) => (
          <label key={option.value} className="flex cursor-pointer items-start gap-3 px-4 py-3">
            <input
              type="radio"
              name="daily-minutes"
              value={option.value}
              checked={value === option.value}
              onChange={() => save.mutate({ daily_minutes: option.value })}
              className="mt-1 accent-accent"
            />
            <span className="min-w-0 flex-1">
              <span className="block font-medium">{option.value}分</span>
              <span className="block text-sm text-muted">{option.detail}</span>
            </span>
          </label>
        ))}
      </div>
      <p className="text-xs text-muted">ホームの「今日のメニュー」の量が変わります。</p>
      {save.isError && <ErrorAlert error={save.error} />}
    </div>
  )
}

/** When the quiz shows a word's AI explanation without its button. */
function AutoExplanationPicker({ value }: { value: AutoExplanation }) {
  const save = useSaveSettings()
  return (
    <div className="space-y-1.5">
      <span id="auto-explanation-label" className="block text-sm font-bold text-ink-soft">
        AI解説の自動生成
      </span>
      <div
        role="radiogroup"
        aria-labelledby="auto-explanation-label"
        className="divide-y divide-line-soft rounded-2xl border border-line"
      >
        {AUTO_EXPLANATION_OPTIONS.map((option) => (
          <label key={option.value} className="flex cursor-pointer items-start gap-3 px-4 py-3">
            <input
              type="radio"
              name="auto-explanation"
              value={option.value}
              checked={value === option.value}
              onChange={() => save.mutate({ auto_explanation: option.value })}
              className="mt-1 accent-accent"
            />
            <span className="min-w-0 flex-1">
              <span className="block font-medium">{option.label}</span>
              <span className="block text-sm text-muted">{option.detail}</span>
            </span>
          </label>
        ))}
      </div>
      <p className="text-xs text-muted">
        保存済みの解説は料金なしで表示します。まだない単語だけAIが作ります（API料金）。
      </p>
      {save.isError && <ErrorAlert error={save.error} />}
    </div>
  )
}

export function SettingsPage() {
  const settings = useQuery({ queryKey: ['settings'], queryFn: getSettings })

  return (
    <div className="space-y-10">
      <PageHeader title="設定" />
      {settings.isError ? (
        <ErrorAlert error={settings.error} />
      ) : settings.data ? (
        <>
          <AiSection settings={settings.data} />
          <section aria-labelledby="book-heading" className="space-y-2">
            <h3 id="book-heading" className="font-medium">
              単語帳
            </h3>
            <ul className="divide-y divide-line-soft rounded-2xl border border-line">
              {[
                { to: '/tags', title: 'シーン（タグ）の管理', detail: '追加・名前の変更・削除' },
                {
                  to: '/entries',
                  title: '翻訳したフレーズ',
                  detail: 'これまでに調べたフレーズの一覧',
                },
              ].map((link) => (
                <li key={link.to}>
                  <Link
                    to={link.to}
                    className="flex items-center gap-3 px-4 py-3.5 hover:text-accent"
                  >
                    <span className="min-w-0 flex-1">
                      <span className="block font-medium">{link.title}</span>
                      <span className="block text-sm text-muted">{link.detail}</span>
                    </span>
                    <span aria-hidden="true" className="text-muted">
                      ›
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
          <section className="space-y-3">
            <h3 className="font-medium">学習</h3>
            <DailyMinutesPicker value={settings.data.daily_minutes} />
            <AutoExplanationPicker value={settings.data.auto_explanation} />
            <p className="text-sm text-muted">
              1日の目標・1回の問題数・制限時間は
              <Link to="/study" className="mx-0.5 text-accent hover:underline">
                学習ページ
              </Link>
              で、学習を始める前に変えられます。
            </p>
          </section>
          <BackupSection />
          <WordbookSection />
        </>
      ) : (
        <p className="text-muted">読み込み中…</p>
      )}
    </div>
  )
}

/** The key field with save, check and (for a key entered here) remove. */
function KeyControls({ status }: { status: ApiKeyStatus }) {
  const [draft, setDraft] = useState('')
  const save = useSaveSettings()
  const check = useMutation({ mutationFn: () => checkApiKey(status.provider) })
  const field = `${status.provider}_api_key` as const
  const store = (key: string | null) =>
    save.mutate({ [field]: key }, { onSuccess: () => setDraft('') })

  return (
    <div className="space-y-2">
      <form
        onSubmit={(e) => {
          e.preventDefault()
          if (draft.trim()) store(draft.trim())
        }}
        className="flex gap-2"
      >
        <input
          id={`key-${status.provider}`}
          type="password"
          aria-label={`${status.label}のAPIキー`}
          autoComplete="off"
          spellCheck={false}
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder={status.source ? '新しいキーで置き換える' : 'キーを貼り付ける'}
          className="min-w-0 flex-1 rounded-xl border border-line bg-white px-3 py-2 text-base focus:border-accent focus:outline-none"
        />
        <button
          type="submit"
          aria-label={`${status.label}のキーを保存`}
          disabled={!draft.trim() || save.isPending}
          className="shrink-0 rounded-full bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-strong disabled:opacity-40"
        >
          保存
        </button>
      </form>
      {status.source && (
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <button
            type="button"
            onClick={() => check.mutate()}
            disabled={check.isPending}
            className="rounded-full border border-line px-3 py-1 hover:border-accent hover:text-accent disabled:opacity-50"
          >
            接続テスト
          </button>
          {status.source === 'app' && (
            <button
              type="button"
              aria-label={`${status.label}のキーを削除`}
              onClick={() => {
                if (window.confirm(`${status.label}のキーを削除しますか？`)) store(null)
              }}
              className="text-red-700 hover:underline"
            >
              削除
            </button>
          )}
          {check.isPending && <span className="text-muted">確認中…</span>}
          {check.data && (
            <span className={check.data.ok ? 'text-accent' : 'text-red-700'}>
              {check.data.message}
            </span>
          )}
        </div>
      )}
      {(save.isError || check.isError) && <ErrorAlert error={save.error ?? check.error} />}
    </div>
  )
}

/** One connected AI: its models to pick from, and its key folded away. */
function ProviderCard({
  status,
  models,
  current,
  onPick,
  saving,
}: {
  status: ApiKeyStatus
  models: AiModelOption[]
  current: string
  onPick: (id: string) => void
  saving: boolean
}) {
  return (
    <section aria-label={status.label} className="space-y-3 rounded-2xl border border-line p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h4 className="font-bold">{status.label}</h4>
        <span className="rounded-full bg-accent-soft px-2 py-0.5 text-xs font-bold text-accent-strong">
          接続済み
        </span>
      </div>
      <div className="space-y-1 rounded-xl bg-paper-dim px-3 py-2 text-sm">
        <p className="flex flex-wrap items-baseline gap-x-2">
          <span className="text-muted">APIキー</span>
          <code className="font-mono tracking-wide break-all">{status.masked}</code>
          <span className="text-xs text-muted">
            （{status.source === 'app' ? 'この画面で入れたキー' : 'backend/.env のキー'}）
          </span>
        </p>
        <p className="text-xs text-muted">このカードのモデルはすべてこのキーで動きます</p>
      </div>
      <div className="space-y-2">
        {models.map((m) => (
          <label key={m.id} className="flex items-center gap-2 text-sm">
            <input
              type="radio"
              name="ai_model"
              value={m.id}
              checked={m.id === current}
              disabled={saving}
              onChange={() => onPick(m.id)}
              className="accent-accent"
            />
            {m.label}
          </label>
        ))}
      </div>
      <details className="group border-t border-line-soft pt-3">
        <summary className="cursor-pointer text-sm text-muted hover:text-ink">キーを管理</summary>
        <div className="mt-3 space-y-2">
          <p className="text-sm text-muted">
            {status.source === 'app'
              ? '新しいキーを入れると置き換わります。削除すると backend/.env のキー（あれば）に戻ります。'
              : 'ここでキーを入れると、backend/.env のキーより優先されます。'}
          </p>
          <KeyControls status={status} />
        </div>
      </details>
    </section>
  )
}

function AiSection({ settings }: { settings: AppSettings }) {
  const save = useSaveSettings()
  const connected = settings.api_keys.filter((k) => k.source)
  const others = settings.api_keys.filter((k) => !k.source)
  const current = settings.available_models.find((m) => m.id === settings.ai_model)
  const currentHasKey = connected.some((k) => k.provider === current?.provider)

  return (
    <section aria-labelledby="ai-heading" className="space-y-4">
      <div className="space-y-1">
        <h3 id="ai-heading" className="font-medium">
          AI
        </h3>
        {current && <p className="text-sm text-muted">使用中: {current.label}</p>}
        {save.isSuccess && <p className="text-sm text-accent">保存しました</p>}
      </div>
      {current && !currentHasKey && (
        <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
          使用中のモデルのキーがありません。キーを入れるか、下から別のモデルを選んでください（このままではお試し用のモックAIが答えます）。
        </p>
      )}
      {connected.length === 0 && (
        <p className="text-sm text-muted">
          まだAIにつながっていません。下の「ほかのAIを追加」からキーを入れてください。
        </p>
      )}
      {connected.map((k) => (
        <ProviderCard
          key={k.provider}
          status={k}
          models={settings.available_models.filter((m) => m.provider === k.provider)}
          current={settings.ai_model}
          onPick={(id) => save.mutate({ ai_model: id })}
          saving={save.isPending}
        />
      ))}
      {save.isError && <ErrorAlert error={save.error} />}
      {others.length > 0 && (
        <details
          role="group"
          aria-label="ほかのAIを追加"
          className="rounded-2xl border border-dashed border-line p-4"
        >
          <summary className="flex cursor-pointer items-center gap-1.5 text-sm font-medium text-accent">
            <PlusIcon className="size-4" />
            ほかのAIを追加
          </summary>
          <ul className="mt-4 space-y-4">
            {others.map((k) => (
              <li key={k.provider} className="space-y-2">
                <label htmlFor={`key-${k.provider}`} className="text-sm font-medium">
                  {k.label}
                </label>
                <KeyControls status={k} />
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  )
}

function BackupSection() {
  return (
    <section className="space-y-2">
      <h3 className="font-medium">データのバックアップ</h3>
      <p className="text-sm text-muted">
        登録したフレーズと学習履歴はすべて1つのSQLiteファイルに入っています。
        ダウンロードしたファイルを backend/dev.db と差し替えれば復元できます。
        この画面で設定したAPIキーもファイルに入るので、人に渡さないでください。
      </p>
      <a
        href={backupUrl()}
        download
        className="inline-block rounded-full border border-accent px-4 py-2 text-sm font-medium text-accent hover:bg-accent-soft"
      >
        バックアップをダウンロード
      </a>
    </section>
  )
}
