import type { IeltsPart } from '../types/ielts'

interface PartInfo {
  label: string
  /** Minutes the part gets in the exam (writing tasks). */
  minutes?: number
  /** Fewest words the task asks for. */
  minWords?: number
}

export const PARTS: Record<IeltsPart, PartInfo> = {
  writing_task1: { label: 'Writing Task 1', minutes: 20, minWords: 150 },
  writing_task2: { label: 'Writing Task 2', minutes: 40, minWords: 250 },
  reading_section1: { label: 'Reading Section 1' },
  reading_section2: { label: 'Reading Section 2' },
  reading_section3: { label: 'Reading Section 3' },
  listening_part1: { label: 'Listening Part 1' },
  listening_part2: { label: 'Listening Part 2' },
  listening_part3: { label: 'Listening Part 3' },
  listening_part4: { label: 'Listening Part 4' },
  speaking_part1: { label: 'Speaking Part 1' },
  speaking_part2: { label: 'Speaking Part 2' },
  speaking_part3: { label: 'Speaking Part 3' },
}

export function isIeltsPart(value: string | undefined): value is IeltsPart {
  return value !== undefined && value in PARTS
}

export const ESSAY_TYPE_LABELS: Record<string, string> = {
  opinion: '賛成・反対',
  discussion: '両論＋意見',
  advantages: '利点と欠点',
  problem_solution: '原因・問題と解決策',
  two_part: '2つの質問',
}

// Words as IELTS counts them (the backend counts the same way): "don't" and
// "well-known" are one word each.
const WORD = /[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*/g

export function wordCount(text: string): number {
  return text.match(WORD)?.length ?? 0
}

/** Seconds as m:ss; overtime (negative) shows how far past. */
export function formatClock(seconds: number): string {
  const s = Math.abs(seconds)
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}
