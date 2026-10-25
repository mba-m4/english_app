import type { SourceLang, SuggestResponse } from '../types/ai'
import { buildUrl, request } from './client'

/** Translate Japanese or English text into English expressions. Without `sourceLang`
 * the server guesses the language (any kana or kanji means Japanese). */
export function suggestExpressions(
  text: string,
  sourceLang?: SourceLang,
): Promise<SuggestResponse> {
  return request(buildUrl('/api/ai/suggest'), {
    method: 'POST',
    body: JSON.stringify({ text, source_lang: sourceLang }),
  })
}
