import type { SuggestResponse } from '../types/ai'
import { buildUrl, request } from './client'

export function suggestExpressions(japaneseText: string): Promise<SuggestResponse> {
  return request(buildUrl('/api/ai/suggest'), {
    method: 'POST',
    body: JSON.stringify({ japanese_text: japaneseText }),
  })
}
