import type { SuggestedExpression } from '../types/ai'

interface SuggestionListProps {
  suggestions: SuggestedExpression[]
  selected: number[]
  onToggle: (index: number) => void
}

export function SuggestionList({ suggestions, selected, onToggle }: SuggestionListProps) {
  return (
    <ul className="space-y-2">
      {suggestions.map((s, index) => {
        const id = `suggestion-${index}`
        return (
          <li key={id} className="rounded-lg border border-stone-200 bg-white p-3">
            <div className="flex items-start gap-3">
              <input
                id={id}
                type="checkbox"
                checked={selected.includes(index)}
                onChange={() => onToggle(index)}
                className="mt-1.5 size-4 accent-emerald-700"
              />
              <div className="min-w-0 flex-1 space-y-1">
                <div className="flex flex-wrap items-baseline gap-2">
                  <label htmlFor={id} className="font-medium break-words">
                    {s.english_text}
                  </label>
                  <span className="rounded bg-stone-100 px-2 py-0.5 text-xs text-stone-700">
                    {s.formality}
                  </span>
                </div>
                <p className="text-sm text-stone-700">{s.nuance}</p>
                <div className="border-l-2 border-emerald-200 pl-3 text-sm">
                  <p>{s.example_sentence}</p>
                  <p className="text-stone-500">{s.example_translation}</p>
                </div>
              </div>
            </div>
          </li>
        )
      })}
    </ul>
  )
}
