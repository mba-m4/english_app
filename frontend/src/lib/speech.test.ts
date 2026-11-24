import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { canListen, recognizeEnglish, speak, speechNeedsUnlock, unlockSpeech } from './speech'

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

  it('tries once more when nothing starts, still in a natural voice, then reports it', () => {
    const synth = stubSynth()
    const failed = vi.fn()

    speak('hello', failed)
    vi.advanceTimersByTime(150 + 2600)
    expect(failed).not.toHaveBeenCalled()
    expect(spoken(synth)).toHaveLength(2)
    // Without a voice Chrome may pick a novelty one for en-US, so the natural one stays.
    expect(spoken(synth)[1].voice).toEqual({ lang: 'en-US', name: 'Samantha' })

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

  it('drops a line still waiting to be spoken when a newer one comes (no double reading)', () => {
    const synth = stubSynth()

    // React's development check runs the "read the question" effect twice.
    speak("I'm tired.")
    speak("I'm tired.")
    vi.advanceTimersByTime(150)
    spoken(synth)[0]?.onstart?.()
    vi.advanceTimersByTime(6000)

    expect(spoken(synth).map((u) => u.text)).toEqual(["I'm tired."])
  })

  it('does not retry a line that a newer one replaced', () => {
    const synth = stubSynth()

    speak('old')
    vi.advanceTimersByTime(150)
    speak('new')
    vi.advanceTimersByTime(150)
    spoken(synth)[1].onstart?.()
    vi.advanceTimersByTime(6000)

    expect(spoken(synth).map((u) => u.text)).toEqual(['old', 'new'])
  })

  it('waits for the voice list when it is not loaded yet, rather than letting Chrome pick', () => {
    let voices: { lang: string; name: string }[] = []
    const listeners: (() => void)[] = []
    const synth = stubSynth({
      getVoices: () => voices,
      addEventListener: (_: string, fn: () => void) => listeners.push(fn),
      removeEventListener: vi.fn(),
    })

    speak('hello')
    vi.advanceTimersByTime(150)
    expect(synth.speak).not.toHaveBeenCalled()

    voices = [
      { lang: 'en-US', name: 'Albert' },
      { lang: 'en-US', name: 'Samantha' },
    ]
    listeners.forEach((fn) => fn())
    vi.advanceTimersByTime(150)

    expect(spoken(synth)[0].voice).toEqual({ lang: 'en-US', name: 'Samantha' })
  })
})

describe('speechNeedsUnlock', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('is only for iPhone and iPad, where a silent line can be heard elsewhere', () => {
    vi.stubGlobal('navigator', {
      userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0)',
      maxTouchPoints: 5,
    })
    expect(speechNeedsUnlock()).toBe(true)

    vi.stubGlobal('navigator', {
      userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/131',
      maxTouchPoints: 0,
    })
    expect(speechNeedsUnlock()).toBe(false)

    // iPadOS reports itself as a Mac with touch.
    vi.stubGlobal('navigator', {
      userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Safari',
      maxTouchPoints: 5,
    })
    expect(speechNeedsUnlock()).toBe(true)
  })
})
