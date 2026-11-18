import type { Cefr } from '../types/vocab'

export function CefrBadge({ cefr }: { cefr: Cefr | null }) {
  return (
    <span
      className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-bold ${
        cefr ? 'bg-accent-soft text-accent-strong' : 'bg-line-soft text-muted'
      }`}
    >
      {cefr ?? '未判定'}
    </span>
  )
}
