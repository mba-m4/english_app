import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { canListen, recognizeEnglish, speak, unlockSpeech } from './speech'

class FakeRecognition {
  static transcript: string | null = "I'm tired"
  static error: string | null = null
  static last: FakeRecognition
  lang = ''
  interimResults = true
  maxAlternatives = 5
  onresult: ((event: unknown) => void) | null = null
  onerror: ((event: { error: string }) => void) | null = null
  onend: (() => void) | null = null
  constructor() {
    FakeRecognition.last = this
  }
  start() {
    if (FakeRecognition.error) this.onerror?.({ error: FakeRecognition.error })
    else if (FakeRecognition.transcript !== null)
      this.onresult?.({ results: [[{ transcript: FakeRecognition.transcript }]] })
    this.onend?.()
  }
  abort() {}
}

afterEach(() => {
  vi.unstubAllGlobals()
  FakeRecognition.transcript = "I'm tired"
  FakeRecognition.error = null
})

describe('speech recognition', () => {
  it('is unavailable without browser support', () => {
    vi.stubGlobal('SpeechRecognition', undefined)
    vi.stubGlobal('webkitSpeechRecognition', undefined)

    expect(canListen()).toBe(false)
  })

  it('transcribes one English utterance, also via the webkit prefix', async () => {
    vi.stubGlobal('SpeechRecognition', undefined)
    vi.stubGlobal('webkitSpeechRecognition', FakeRecognition)

    expect(canListen()).toBe(true)
    await expect(recognizeEnglish()).resolves.toBe("I'm tired")
    expect(FakeRecognition.last.lang).toBe('en-US')
    expect(FakeRecognition.last.interimResults).toBe(false)
  })

  it('rejects when nothing was heard or recognition fails', async () => {
    vi.stubGlobal('SpeechRecognition', FakeRecognition)

    FakeRecognition.transcript = null
    await expect(recognizeEnglish()).rejects.toThrow('聞き取れませんでした')

    FakeRecognition.error = 'not-allowed'
    await expect(recognizeEnglish()).rejects.toThrow('マイクが使えません')
  })
})

class FakeUtterance {
  lang = ''
  volume = 1
  rate = 1
  voice: unknown = null
  onstart: (() => void) | null = null
  onerror: ((e: { error: string }) => void) | null = null
  text: string
  constructor(text: string) {
    this.text = text
  }
}

function stubSynth(extra: Record<string, unknown> = {}) {
  const synth = {
    speak: vi.fn(),
    cancel: vi.fn(),
    resume: vi.fn(),
    speaking: false,
    pending: false,
    getVoices: () => [
      { lang: 'ja-JP', name: 'Kyoko' },
      { lang: 'en-US', name: 'Albert' },
      { lang: 'en-US', name: 'Bad News' },
      { lang: 'en-US', name: 'Samantha' },
    ],
    ...extra,
  }
  vi.stubGlobal('speechSynthesis', synth)
  vi.stubGlobal('SpeechSynthesisUtterance', FakeUtterance)
  return synth
}

describe('speech synthesis', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })
  afterEach(() => {
    vi.useRealTimers()
  })

  const spoken = (synth: ReturnType<typeof stubSynth>) =>
    synth.speak.mock.calls.map((c) => c[0] as FakeUtterance)

  it('reads in a natural English voice', () => {
    const synth = stubSynth()

    speak("I'm tired.")
    vi.advanceTimersByTime(150)

    const [utterance] = spoken(synth)
    expect(utterance.text).toBe("I'm tired.")
    expect(utterance.lang).toBe('en-US')
    expect(utterance.voice).toEqual({ lang: 'en-US', name: 'Samantha' })
  })

  it('clears a stuck queue first, then speaks a moment later (Chrome drops a line spoken right after cancel)', () => {
    const synth = stubSynth()

    speak('one')

    expect(synth.cancel).toHaveBeenCalled()
    expect(synth.speak).not.toHaveBeenCalled()
    vi.advanceTimersByTime(150)
    expect(synth.speak).toHaveBeenCalledTimes(1)
  })

  it('tries once more in the default voice when nothing starts, then reports it', () => {
    const synth = stubSynth()
    const failed = vi.fn()

    speak('hello', failed)
    vi.advanceTimersByTime(150 + 2600)
    expect(failed).not.toHaveBeenCalled()
    expect(spoken(synth)).toHaveLength(2)
    expect(spoken(synth)[1].voice).toBeNull()

    vi.advanceTimersByTime(150 + 2600)
    expect(failed).toHaveBeenCalledWith('no-start')
  })

  it('does not retry or report once the line has started', () => {
    const synth = stubSynth()
    const failed = vi.fn()

    speak('hello', failed)
    vi.advanceTimersByTime(150)
    spoken(synth)[0].onstart?.()
    vi.advanceTimersByTime(6000)

    expect(spoken(synth)).toHaveLength(1)
    expect(failed).not.toHaveBeenCalled()
  })

  it('reports why a line could not be played', () => {
    const synth = stubSynth()
    const failed = vi.fn()

    speak('hello', failed)
    vi.advanceTimersByTime(150)
    spoken(synth)[0].onerror?.({ error: 'not-allowed' })

    expect(failed).toHaveBeenCalledWith('not-allowed')
  })

  it('is unlocked by a silent line during a tap, as iPhone Safari requires', () => {
    const synth = stubSynth()

    unlockSpeech()

    const [utterance] = spoken(synth)
    expect(utterance.volume).toBe(0)
    // Not blank: Chrome can leave a blank line "speaking" forever and jam the queue.
    expect(utterance.text.trim()).not.toBe('')
  })

  it('skips the novelty voices macOS lists as English (Albert, Bad News…)', () => {
    const synth = stubSynth({
      getVoices: () => [
        { lang: 'en-US', name: 'Albert' },
        { lang: 'en-US', name: 'Bubbles' },
        { lang: 'en-GB', name: 'Daniel' },
      ],
    })

    speak('hello')
    vi.advanceTimersByTime(150)

    expect(spoken(synth)[0].voice).toEqual({ lang: 'en-GB', name: 'Daniel' })
  })
})
