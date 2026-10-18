import { zodResolver } from '@hookform/resolvers/zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { backupUrl, getSettings, updateSettings } from '../api/settings'
import { WordbookSection } from '../components/WordbookSection'
import type { AppSettings, SettingsUpdate, TimeLimit } from '../types/settings'

const TIME_LIMITS: TimeLimit[] = [3, 5, 7, 10]

const schema = z.object({
  ai_model: z.enum(['claude-haiku-4-5', 'claude-sonnet-5-5']),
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

  if (settings.isError) {
    return (
      <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
        {settings.error.message}
      </p>
    )
  }
  if (!settings.data) return <p className="text-stone-500">読み込み中…</p>

  return (
    <div className="space-y-8">
      <h2 className="text-xl font-semibold">設定</h2>
      <SettingsForm settings={settings.data} />
      <section className="space-y-2">
        <h3 className="font-medium">データのバックアップ</h3>
        <p className="text-sm text-stone-600">
          登録したフレーズと学習履歴はすべて1つのSQLiteファイルに入っています。
          ダウンロードしたファイルを backend/dev.db と差し替えれば復元できます。
        </p>
        <a
          href={backupUrl()}
          download
          className="inline-block rounded-md border border-emerald-700 px-4 py-2 text-sm font-medium text-emerald-800 hover:bg-emerald-50"
        >
          バックアップをダウンロード
        </a>
      </section>
      <WordbookSection />
    </div>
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
        {settings.available_models.map((m) => (
          <label key={m.id} className="flex items-center gap-2 text-sm">
            <input
              type="radio"
              value={m.id}
              className="accent-emerald-700"
              {...register('ai_model')}
            />
            {m.label}
          </label>
        ))}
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
          className="w-32 rounded-md border border-stone-300 bg-white px-3 py-2 focus:border-emerald-600 focus:outline-none"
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
          className="rounded-md border border-stone-300 bg-white px-3 py-2 focus:border-emerald-600 focus:outline-none"
          {...register('time_limit_seconds')}
        >
          {TIME_LIMITS.map((s) => (
            <option key={s} value={s}>
              {s}秒
            </option>
          ))}
          <option value="">無制限</option>
        </select>
        <p className="mt-1 text-sm text-stone-500">
          時間切れは「わからない」と同じ扱いになります。
        </p>
      </div>

      <div className="flex items-center gap-3">
        <button
          type="submit"
          disabled={save.isPending}
          className="rounded-md bg-emerald-700 px-5 py-2 font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
        >
          保存
        </button>
        {save.isSuccess && <span className="text-sm text-emerald-800">保存しました</span>}
        {save.isError && (
          <span role="alert" className="text-sm text-red-700">
            {save.error.message}
          </span>
        )}
      </div>
    </form>
  )
}
