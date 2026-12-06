/** Short chimes for answers, synthesized with Web Audio (no sound files). */
import type { ReviewResult } from '../types/study'

let context: AudioContext | null = null

function audio(): AudioContext | null {
  const Context = typeof window === 'undefined' ? undefined : window.AudioContext
  if (!Context) return null
  context ??= new Context()
  // Browsers start the context suspended until the page is touched; answering is a touch.
  if (context.state === 'suspended') void context.resume()
  return context
}

// [frequency Hz, start s, length s]
type Note = [number, number, number]
// "Ding-dong" up a fourth for a right answer, a low falling buzz for a wrong one.
const RIGHT: Note[] = [
  [880, 0, 0.12],
  [1318.5, 0.1, 0.3],
]
const WRONG: Note[] = [
  [311, 0, 0.16],
  [233, 0.15, 0.3],
]

function play(notes: Note[], wave: OscillatorType, volume: number) {
  const ctx = audio()
  if (!ctx) return
  for (const [hz, at, length] of notes) {
    const start = ctx.currentTime + at
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    osc.type = wave
    osc.frequency.setValueAtTime(hz, start)
    gain.gain.setValueAtTime(0.0001, start)
    gain.gain.linearRampToValueAtTime(volume, start + 0.01)
    gain.gain.exponentialRampToValueAtTime(0.0001, start + length)
    osc.connect(gain)
    gain.connect(ctx.destination)
    osc.start(start)
    osc.stop(start + length + 0.02)
  }
}

/** The chime for a graded answer; nothing for a skip. */
export function playResultSound(result: ReviewResult) {
  if (result === 'correct') play(RIGHT, 'sine', 0.25)
  else if (result === 'incorrect') play(WRONG, 'triangle', 0.2)
}
