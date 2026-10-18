import { canSpeak, speak } from '../lib/speech'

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
      className="shrink-0 rounded px-1.5 py-0.5 text-sm text-stone-500 hover:bg-emerald-50 hover:text-emerald-800"
    >
      🔊
    </button>
  )
}
