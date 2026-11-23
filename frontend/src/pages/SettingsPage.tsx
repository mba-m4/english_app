import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { backupUrl, checkApiKey, getSettings, updateSettings } from '../api/settings'
import { ErrorAlert, PageHeader } from '../components/TileGrid'
import { WordbookSection } from '../components/WordbookSection'
import type { ApiKeyStatus, AppSettings, SettingsUpdate, TimeLimit } from '../types/settings'

const TIME_LIMITS: TimeLimit[] = [3, 5, 7, 10]

const schema = z.object({
  // Any id from available_models; the backend rejects unknown ones.
  ai_model: z.string().min(1),
  daily_goal: z.coerce
    .number<string>()
    .int('1〜1000の整数を入力してください')
    .min(1, '1〜1000の整数を入力してください')
    .max(1000, '1〜1000の整数を入力してください'),
  time_limit_seconds: z
    .enum(['3', '5', '7', '10', ''])
    .transform((v) => (v ? (Number(v) as TimeLimit) : null)),
})

type FormInput = z.input<typeof schema>
type FormValues = z.output<typeof schema>

export function SettingsPage() {
  const settings = useQuery({ queryKey: ['settings'], queryFn: getSettings })

  return (
    <div className="space-y-8">
      <PageHeader title="設定" back={{ to: '/more', label: 'その他' }} />
      {settings.isError ? (
        <ErrorAlert error={settings.error} />
      ) : settings.data ? (
        <SettingsBody settings={settings.data} />
      ) : (
        <p className="text-muted">読み込み中…</p>
      )}
    </div>
  )
}

function SettingsBody({ settings }: { settings: AppSettings }) {
  return (
    <>
      <SettingsForm settings={settings} />
      <ApiKeysSection keys={settings.api_keys} />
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
      <WordbookSection />
    </>
  )
}

function SettingsForm({ settings }: { settings: AppSettings }) {
  const queryClient = useQueryClient()
  const save = useMutation({
    mutationFn: (data: SettingsUpdate) => updateSettings(data),
    onSuccess: (saved) => {
      queryClient.setQueryData(['settings'], saved)
      queryClient.invalidateQueries({ queryKey: ['study-overview'] })
    },
  })
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<FormInput, unknown, FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      ai_model: settings.ai_model,
      daily_goal: String(settings.daily_goal),
      time_limit_seconds:
        settings.time_limit_seconds === null ? '' : `${settings.time_limit_seconds}`,
    },
  })

  return (
    <form onSubmit={handleSubmit((values) => save.mutate(values))} noValidate className="space-y-5">
      <fieldset className="space-y-2">
        <legend className="mb-1 font-medium">AIモデル</legend>
        {settings.available_models.map((m) => {
          const missing = !settings.api_keys.some((k) => k.provider === m.provider && k.source)
          return (
            <label
              key={m.id}
              className={`flex items-center gap-2 text-sm ${missing ? 'text-muted' : ''}`}
            >
              <input
                type="radio"
                value={m.id}
                disabled={missing}
                className="accent-accent"
                {...register('ai_model')}
              />
              {m.label}
              {missing && <span className="text-xs">（キー未設定）</span>}
            </label>
          )
        })}
      </fieldset>

      <div>
        <label htmlFor="daily_goal" className="mb-1 block font-medium">
          1日の学習目標（問）
        </label>
        <input
          id="daily_goal"
          type="number"
          min={1}
          max={1000}
          inputMode="numeric"
          className="w-32 rounded-xl border border-line bg-white px-3 py-2 focus:border-accent focus:outline-none"
          aria-invalid={errors.daily_goal ? true : undefined}
          {...register('daily_goal')}
        />
        {errors.daily_goal && (
          <p className="mt-1 text-sm text-red-700">{errors.daily_goal.message}</p>
        )}
      </div>

      <div>
        <label htmlFor="time_limit_seconds" className="mb-1 block font-medium">
          1問の制限時間
        </label>
        <select
          id="time_limit_seconds"
          className="rounded-xl border border-line bg-white px-3 py-2 focus:border-accent focus:outline-none"
          {...register('time_limit_seconds')}
        >
          {TIME_LIMITS.map((s) => (
            <option key={s} value={s}>
              {s}秒
            </option>
          ))}
          <option value="">無制限</option>
        </select>
        <p className="mt-1 text-sm text-muted">時間切れは「わからない」と同じ扱いになります。</p>
      </div>

      <div className="flex items-center gap-3">
        <button
          type="submit"
          disabled={save.isPending}
          className="rounded-full bg-accent px-5 py-2 font-medium text-white hover:bg-accent-strong disabled:opacity-50"
        >
          保存
        </button>
        {save.isSuccess && <span className="text-sm text-accent">保存しました</span>}
        {save.isError && (
          <span role="alert" className="text-sm text-red-700">
            {save.error.message}
          </span>
        )}
      </div>
    </form>
  )
}

function ApiKeyRow({ status }: { status: ApiKeyStatus }) {
  const queryClient = useQueryClient()
  const [draft, setDraft] = useState('')
  const field = `${status.provider}_api_key` as const
  const save = useMutation({
    mutationFn: (key: string | null) => updateSettings({ [field]: key }),
    onSuccess: (saved) => {
      setDraft('')
      queryClient.setQueryData(['settings'], saved)
    },
  })
  const check = useMutation({ mutationFn: () => checkApiKey(status.provider) })
  const inputId = `key-${status.provider}`

  return (
    <li className="space-y-2 rounded-2xl border border-line p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <label htmlFor={inputId} className="font-medium">
          {status.label}
        </label>
        <span className={`text-sm ${status.source ? 'text-accent' : 'text-muted'}`}>
          {status.source === 'app'
            ? `この画面で設定済み（…${status.last4}）`
            : status.source === 'env'
              ? `.env で設定済み（…${status.last4}）`
              : '未設定'}
        </span>
      </div>
      <form
        onSubmit={(e) => {
          e.preventDefault()
          if (draft.trim()) save.mutate(draft.trim())
        }}
        className="flex gap-2"
      >
        <input
          id={inputId}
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
              if (window.confirm(`${status.label}のキーを削除しますか？`)) save.mutate(null)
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
      {(save.isError || check.isError) && <ErrorAlert error={save.error ?? check.error} />}
    </li>
  )
}

function ApiKeysSection({ keys }: { keys: ApiKeyStatus[] }) {
  return (
    <section aria-label="APIキー" className="space-y-3">
      <h3 className="font-medium">APIキー</h3>
      <p className="text-sm text-muted">
        ここで入れたキーは backend/.env
        のキーより優先されます。保存したキーは画面に表示されず、末尾4文字だけが見えます。
      </p>
      <ul className="space-y-3">
        {keys.map((k) => (
          <ApiKeyRow key={k.provider} status={k} />
        ))}
      </ul>
    </section>
  )
}
