interface SpeakButtonProps {
  text: string
}

function canSpeak(): boolean {
  return typeof window !== 'undefined' && Boolean(window.speechSynthesis)
}

/** Reads English aloud with the browser's built-in speech synthesis (no server involved). */
export function SpeakButton({ text }: SpeakButtonProps) {
  if (!canSpeak()) return null

  const speak = () => {
    const utterance = new SpeechSynthesisUtterance(text)
    utterance.lang = 'en-US'
    window.speechSynthesis.cancel()
    window.speechSynthesis.speak(utterance)
  }

  return (
    <button
      type="button"
      onClick={speak}
      aria-label={`「${text}」を読み上げ`}
      className="shrink-0 rounded px-1.5 py-0.5 text-sm text-stone-500 hover:bg-emerald-50 hover:text-emerald-800"
    >
      🔊
    </button>
  )
}
