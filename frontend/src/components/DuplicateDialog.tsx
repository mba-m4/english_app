import { sameTextKey } from '../lib/text'
import type { SimilarEntry } from '../types/entry'

interface DuplicateDialogProps {
  japaneseText: string
  candidates: SimilarEntry[]
  onMerge: (entryId: number) => void
  onCreateSeparately: () => void
  onCancel: () => void
  busy: boolean
}

export function DuplicateDialog({
  japaneseText,
  candidates,
  onMerge,
  onCreateSeparately,
  onCancel,
  busy,
}: DuplicateDialogProps) {
  const key = sameTextKey(japaneseText)
  const exactMatch = candidates.some((c) => sameTextKey(c.japanese_text) === key)

  return (
    <div className="fixed inset-0 z-10 flex items-center justify-center bg-stone-900/40 p-4">
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="duplicate-dialog-title"
        className="w-full max-w-md space-y-4 rounded-lg bg-white p-5 shadow-lg"
      >
        <h3 id="duplicate-dialog-title" className="text-lg font-semibold">
          {exactMatch ? '同じフレーズが登録済みです' : '似た登録があります'}
        </h3>
        <p className="text-sm text-stone-600">
          {exactMatch
            ? '同じ日本語は2つ登録できません。既存の登録に表現を追加してください。'
            : '既存の登録に表現を追加するか、別の登録として保存するか選んでください。'}
        </p>
        <ul className="space-y-2">
          {candidates.map((c) => (
            <li key={c.entry_id}>
              <button
                type="button"
                disabled={busy}
                onClick={() => onMerge(c.entry_id)}
                className="w-full rounded-md border border-emerald-700 px-3 py-2 text-left text-emerald-900 hover:bg-emerald-50 disabled:opacity-50"
              >
                「{c.japanese_text}」に追加
              </button>
            </li>
          ))}
        </ul>
        <div className="flex flex-wrap justify-end gap-2">
          <button
            type="button"
            onClick={onCancel}
            className="rounded-md px-3 py-2 text-sm text-stone-600 hover:bg-stone-100"
          >
            キャンセル
          </button>
          {!exactMatch && (
            <button
              type="button"
              disabled={busy}
              onClick={onCreateSeparately}
              className="rounded-md bg-stone-700 px-3 py-2 text-sm font-medium text-white hover:bg-stone-800 disabled:opacity-50"
            >
              別の登録として保存
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
