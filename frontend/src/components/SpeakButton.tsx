import { canSpeak, speak } from '../lib/speech'
import { SpeakerIcon } from './icons'

interface SpeakButtonProps {
  text: string
}

export function SpeakButton({ text }: SpeakButtonProps) {
  if (!canSpeak()) return null

  return (
    <button
      type="button"
      onClick={() => speak(text)}
      aria-label={`「${text}」を読み上げ`}
      className="flex size-9 shrink-0 items-center justify-center rounded-full border border-line bg-white text-ink hover:bg-line-soft"
    >
      <SpeakerIcon width={16} height={16} />
    </button>
  )
}
