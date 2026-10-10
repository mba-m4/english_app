import type { MasteryStatus } from '../../types/study'

export const STATUS_LABELS: Record<MasteryStatus, string> = {
  new: '未学習',
  weak: '苦手',
  learning: 'うろ覚え',
  almost: 'ほぼ覚えた',
  mastered: '覚えた',
}
