/** The browser's built-in speech synthesis; no server involved. */
export function canSpeak(): boolean {
  return typeof window !== 'undefined' && Boolean(window.speechSynthesis)
}

/** Reads English aloud, interrupting anything already being read. */
export function speak(text: string): void {
  if (!canSpeak()) return
  const utterance = new SpeechSynthesisUtterance(text)
  utterance.lang = 'en-US'
  window.speechSynthesis.cancel()
  window.speechSynthesis.speak(utterance)
}
