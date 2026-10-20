import { afterEach, describe, expect, it, vi } from 'vitest'
import { canListen, recognizeEnglish } from './speech'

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
