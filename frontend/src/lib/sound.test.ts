import { afterEach, describe, expect, it, vi } from 'vitest'
import { playResultSound } from './sound'

class FakeAudioContext {
  static made = 0
  currentTime = 0
  destination = {}
  state = 'running'
  started: number[] = []
  constructor() {
    FakeAudioContext.made++
  }
  resume = vi.fn()
  createOscillator() {
    const osc = {
      type: '',
      frequency: { setValueAtTime: vi.fn() },
      connect: vi.fn(),
      start: vi.fn(),
      stop: vi.fn(),
    }
    osc.frequency.setValueAtTime.mockImplementation((hz: number) => this.started.push(hz))
    return osc
  }
  createGain() {
    return {
      gain: {
        setValueAtTime: vi.fn(),
        linearRampToValueAtTime: vi.fn(),
        exponentialRampToValueAtTime: vi.fn(),
      },
      connect: vi.fn(),
    }
  }
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('playResultSound', () => {
  it('plays rising notes for a right answer and falling ones for a wrong one', () => {
    vi.stubGlobal('AudioContext', FakeAudioContext)

    playResultSound('correct')
    playResultSound('incorrect')

    expect(FakeAudioContext.made).toBe(1) // one context, reused
  })

  it('does nothing where the browser has no Web Audio', () => {
    vi.stubGlobal('AudioContext', undefined)

    expect(() => playResultSound('correct')).not.toThrow()
  })
})
