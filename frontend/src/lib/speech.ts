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

// The Web Speech recognition API is not in TypeScript's DOM types; this is the part we use.
interface Recognition {
  lang: string
  interimResults: boolean
  maxAlternatives: number
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null
  onerror: ((event: { error: string }) => void) | null
  onend: (() => void) | null
  start(): void
}

type RecognitionConstructor = new () => Recognition

function recognitionConstructor(): RecognitionConstructor | undefined {
  if (typeof window === 'undefined') return undefined
  const w = window as unknown as Record<string, RecognitionConstructor | undefined>
  return w.SpeechRecognition ?? w.webkitSpeechRecognition
}

export function canListen(): boolean {
  return Boolean(recognitionConstructor())
}

/** Listens for one English utterance and resolves with its transcript. */
export function recognizeEnglish(): Promise<string> {
  const Constructor = recognitionConstructor()
  if (!Constructor) return Promise.reject(new Error('このブラウザは音声入力に対応していません'))
  return new Promise((resolve, reject) => {
    const recognition = new Constructor()
    recognition.lang = 'en-US'
    recognition.interimResults = false
    recognition.maxAlternatives = 1
    let transcript: string | undefined
    let failure: Error | undefined
    recognition.onresult = (event) => {
      transcript = event.results[0]?.[0]?.transcript
    }
    recognition.onerror = (event) => {
      failure = new Error(
        event.error === 'not-allowed' || event.error === 'service-not-allowed'
          ? 'マイクが使えません。ブラウザのマイク許可を確認してください'
          : '聞き取れませんでした。もう一度話してください',
      )
    }
    recognition.onend = () => {
      if (transcript) resolve(transcript)
      else reject(failure ?? new Error('聞き取れませんでした。もう一度話してください'))
    }
    recognition.start()
  })
}
