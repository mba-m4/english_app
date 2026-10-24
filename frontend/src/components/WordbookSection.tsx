import { useMutation, useQueryClient } from '@tanstack/react-query'
import { importWordbook, wordbookExportUrl } from '../api/wordbook'

class NotJsonError extends Error {
  constructor() {
    super('JSONファイルとして読めませんでした')
  }
}

async function readJson(file: File): Promise<unknown> {
  try {
    return JSON.parse(await file.text())
  } catch {
    throw new NotJsonError()
  }
}

export function WordbookSection() {
  const queryClient = useQueryClient()
  const upload = useMutation({
    mutationFn: async (file: File) => importWordbook(await readJson(file)),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['entries'] })
      queryClient.invalidateQueries({ queryKey: ['tags'] })
      queryClient.invalidateQueries({ queryKey: ['study-overview'] })
    },
  })

  return (
    <section className="space-y-2">
      <h3 className="font-medium">単語帳の共有</h3>
      <p className="text-sm text-muted">
        フレーズ・英語表現・例文・タグをJSONファイルに書き出せます（学習履歴は含みません）。
        読み込むと、まだ登録していないフレーズだけが追加されます。
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <a
          href={wordbookExportUrl()}
          download
          className="inline-block rounded-full border border-accent px-4 py-2 text-sm font-medium text-accent hover:bg-accent-soft"
        >
          単語帳をエクスポート
        </a>
        <label className="text-sm">
          <span className="mr-2">単語帳ファイルを読み込む</span>
          <input
            type="file"
            accept="application/json,.json"
            disabled={upload.isPending}
            onChange={(e) => {
              const file = e.target.files?.[0]
              e.target.value = ''
              if (file) upload.mutate(file)
            }}
            className="text-sm"
          />
        </label>
      </div>
      {upload.data && (
        <div
          role="status"
          className="rounded-full bg-accent-soft px-3 py-2 text-sm text-accent-strong"
        >
          <p>{upload.data.created}件を追加しました</p>
          {upload.data.skipped.length > 0 && (
            <p>登録済みのためスキップ: {upload.data.skipped.join('、')}</p>
          )}
        </div>
      )}
      {upload.error && (
        <p role="alert" className="rounded-xl bg-red-50 px-3 py-2 text-sm text-red-800">
          {upload.error.message}
        </p>
      )}
    </section>
  )
}
