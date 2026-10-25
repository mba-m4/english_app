import type { SourceLang, SuggestResponse, WordDescription } from '../types/ai'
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

/** Describe one word like a dictionary entry, without saving it. */
export function lookUpWord(text: string): Promise<WordDescription> {
  return request(buildUrl('/api/ai/word'), { method: 'POST', body: JSON.stringify({ text }) })
}
