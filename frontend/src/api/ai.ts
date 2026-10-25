import type { SuggestResponse } from '../types/ai'
import { buildUrl, request } from './client'

/** Translate Japanese or English text into English expressions. */
export function suggestExpressions(text: string): Promise<SuggestResponse> {
  return request(buildUrl('/api/ai/suggest'), {
    method: 'POST',
    body: JSON.stringify({ text }),
  })
}
