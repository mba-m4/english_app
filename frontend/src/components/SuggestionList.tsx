import type { SuggestedExpression } from '../types/ai'

interface SuggestionListProps {
  suggestions: SuggestedExpression[]
}

export function SuggestionList({ suggestions }: SuggestionListProps) {
  return (
    <ul className="space-y-2">
      {suggestions.map((s, index) => {
        return (
          <li key={index} className="space-y-1 rounded-lg border border-line bg-white p-3">
            <div className="flex flex-wrap items-baseline gap-2">
              <p className="font-medium break-words">{s.english_text}</p>
              <span className="rounded bg-line-soft px-2 py-0.5 text-xs text-ink-soft">
                {s.formality}
              </span>
            </div>
            <p className="text-sm text-ink-soft">{s.nuance}</p>
            <div className="border-l-2 border-accent-soft pl-3 text-sm">
              <p>{s.example_sentence}</p>
              <p className="text-muted">{s.example_translation}</p>
            </div>
          </li>
        )
      })}
    </ul>
  )
}
