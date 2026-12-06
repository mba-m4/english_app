interface ChoiceNotesProps {
  /** Wrong choice → what it is (its meaning, or the English of a Japanese choice). */
  notes: Record<string, string>
  selected: string | null | undefined
}

/** What every wrong choice was, so a miss teaches the word that was picked too. */
export function ChoiceNotes({ notes, selected }: ChoiceNotesProps) {
  const entries = Object.entries(notes)
  if (entries.length === 0) return null
  return (
    <div className="space-y-1.5">
      <h4 className="text-xs font-bold tracking-wide text-muted">ほかの選択肢</h4>
      <ul aria-label="ほかの選択肢" className="space-y-1.5">
        {entries.map(([choice, note]) => (
          <li key={choice} className="flex flex-wrap items-baseline gap-x-2 break-words">
            <span className="font-serif font-bold">{choice}</span>
            <span className="text-sm text-ink-soft">{note}</span>
            {choice === selected && (
              <span className="rounded-full bg-red-100 px-2 py-0.5 text-[11px] font-bold text-red-800">
                あなたの答え
              </span>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}
