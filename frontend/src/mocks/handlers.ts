import { delay, http, HttpResponse } from 'msw'
import { findDuplicates } from '../api/entries'
import type { SuggestResponse } from '../types/ai'
import type { SimilarEntry } from '../types/entry'

// Dev-only fake for the AI endpoint so the suggest flow works without an API key.
// Everything else passes through to the real backend, including the duplicate
// lookup this handler uses so duplicate warnings still reflect real data.
export const handlers = [
  http.post('*/api/ai/suggest', async ({ request }) => {
    const { japanese_text: text } = (await request.json()) as { japanese_text: string }
    await delay(600)
    const duplicates: SimilarEntry[] = await findDuplicates(text).catch(() => [])

    const body: SuggestResponse = {
      expressions: [
        {
          english_text: "He's getting on my nerves.",
          formality: 'casual',
          nuance: `【モック】「${text}」のカジュアルな言い方。苛立ちが溜まっている感じ`,
          example_sentence: 'That guy is really getting on my nerves lately.',
          example_translation: 'あいつ最近マジでむかつくんだよね',
        },
        {
          english_text: "He's so annoying.",
          formality: 'neutral',
          nuance: '【モック】一般的で角が立ちにくい言い方',
          example_sentence: "Honestly, he's so annoying when he does that.",
          example_translation: '正直、彼がそれをやるとマジでむかつく',
        },
        {
          english_text: 'He really pisses me off.',
          formality: 'slang',
          nuance: '【モック】かなり強めの口語。親しい相手限定',
          example_sentence: 'He really pisses me off sometimes.',
          example_translation: 'あいつ時々ほんとムカつく',
        },
      ],
      duplicate_candidates: duplicates,
      model: 'mock',
      usage: { input_tokens: 0, output_tokens: 0 },
    }
    return HttpResponse.json(body)
  }),
]
