/** The browser's built-in speech synthesis; no server involved. */
export function canSpeak(): boolean {
  return typeof window !== 'undefined' && Boolean(window.speechSynthesis)
}

// Joke and singing voices macOS lists as English; they must never read a question.
const NOVELTY_VOICES = new Set([
  'Albert',
  'Bad News',
  'Bahh',
  'Bells',
  'Boing',
  'Bubbles',
  'Cellos',
  'Deranged',
  'Good News',
  'Hysterical',
  'Jester',
  'Organ',
  'Pipe Organ',
  'Superstar',
  'Trinoids',
  'Whisper',
  'Wobble',
  'Zarvox',
  'Junior',
  'Ralph',
  'Fred',
  'Kathy',
  'Princess',
])
// Natural voices, best first, when the device has them.
const PREFERRED_VOICES = ['Google US English', 'Samantha', 'Ava', 'Allison', 'Alex', 'Daniel']

/** A natural English voice: a preferred one, else any English one that isn't a novelty. */
function englishVoice(): SpeechSynthesisVoice | undefined {
  const voices = (window.speechSynthesis.getVoices?.() ?? []).filter(
    (v) => v.lang.replace('_', '-').startsWith('en') && !NOVELTY_VOICES.has(v.name),
  )
  for (const name of PREFERRED_VOICES) {
    const voice = voices.find((v) => v.name === name || v.name.startsWith(`${name} `))
    if (voice) return voice
  }
  return voices.find((v) => v.lang.replace('_', '-') === 'en-US') ?? voices[0]
}

/** Why a line wasn't heard: the browser's error code, or 'no-start' when it never began. */
export type SpeechFailure = string

// Chrome silently drops a line spoken right after cancel(): wait this long first.
const CANCEL_GAP_MS = 120
const START_TIMEOUT_MS = 2500

const VOICES_TIMEOUT_MS = 1000

/** Runs `then` once the voice list is loaded (Chrome fills it in a moment after load). */
function withVoices(then: () => void) {
  const synth = window.speechSynthesis
  if ((synth.getVoices?.() ?? []).length > 0 || !synth.addEventListener) {
    then()
    return
  }
  let done = false
  const go = () => {
    if (done) return
    done = true
    synth.removeEventListener?.('voiceschanged', go)
    then()
  }
  synth.addEventListener('voiceschanged', go)
  window.setTimeout(go, VOICES_TIMEOUT_MS)
}

/**
 * Reads English aloud in a natural voice, interrupting anything already being read.
 *
 * Chrome's speech queue can get stuck (nothing ever plays, in every tab), so the queue is
 * always cleared first; a line that still doesn't start is tried once more before `onFail`
 * hears about it. The voice is always chosen here: left to itself, Chrome may read en-US in
 * a novelty voice such as Albert.
 */
export function speak(text: string, onFail?: (reason: SpeechFailure) => void): void {
  if (!canSpeak()) return
  latest += 1
  attempt(text, false, latest, onFail)
}

// Only the most recent speak() may play or retry: an older line still waiting (React's
// development check runs effects twice) would otherwise be read as well.
let latest = 0

function attempt(
  text: string,
  retried: boolean,
  turn: number,
  onFail?: (reason: SpeechFailure) => void,
) {
  const synth = window.speechSynthesis
  synth.cancel()
  synth.resume?.()
  window.setTimeout(
    () =>
      withVoices(() => {
        if (turn !== latest) return
        const utterance = new SpeechSynthesisUtterance(text)
        utterance.lang = 'en-US'
        const voice = englishVoice()
        if (voice) utterance.voice = voice
        let started = false
        const timer = window.setTimeout(() => {
          if (started || turn !== latest) return
          if (retried) onFail?.('no-start')
          else attempt(text, true, turn, onFail)
        }, START_TIMEOUT_MS)
        utterance.onstart = () => {
          started = true
          window.clearTimeout(timer)
        }
        utterance.onerror = (event) => {
          window.clearTimeout(timer)
          // Interrupted by the next line on purpose: not a failure.
          if (event.error !== 'interrupted' && event.error !== 'canceled') onFail?.(event.error)
        }
        synth.speak(utterance)
      }),
    CANCEL_GAP_MS,
  )
}

/** iPhone and iPad (which reports itself as a Mac with touch) only speak after a tap. */
export function speechNeedsUnlock(): boolean {
  if (typeof navigator === 'undefined') return false
  const ua = navigator.userAgent ?? ''
  return /iPhone|iPad|iPod/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1)
}

/**
 * iPhone Safari only speaks after speech has started inside a tap: call this from the tap
 * that starts a session, so the questions can read themselves aloud later.
 */
export function unlockSpeech(): void {
  if (!canSpeak()) return
  // A real (silent, quick) word: a blank one can stay "speaking" forever on Chrome.
  const utterance = new SpeechSynthesisUtterance('ok')
  utterance.volume = 0
  utterance.rate = 2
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
