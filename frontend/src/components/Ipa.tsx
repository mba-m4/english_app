interface IpaProps {
  ipa: string | null | undefined
  className?: string
}

/** A word's pronunciation in IPA between slashes, when it is known. */
export function Ipa({ ipa, className = '' }: IpaProps) {
  if (!ipa) return null
  return (
    <span aria-label="発音記号" className={`font-sans text-muted ${className}`}>
      /{ipa}/
    </span>
  )
}
