import { delay, http, HttpResponse } from 'msw'
import { findDuplicates } from '../api/entries'
import { listTags } from '../api/tags'
import { listVocab } from '../api/vocab'
import type { SuggestResponse, WordDescription } from '../types/ai'
import type { SimilarEntry, TagWithCount } from '../types/entry'
import type { SuggestedVocab } from '../types/vocab'

const word = (
  surface: string,
  headword: string,
  part_of_speech: string,
  meaning_ja: string,
  cefr: SuggestedVocab['cefr'],
): SuggestedVocab => ({ surface, headword, kind: 'word', part_of_speech, meaning_ja, cefr })

// Dev-only fake for the AI endpoint so the suggest flow works without an API key.
// Everything else passes through to the real backend, including the duplicate
// lookup this handler uses so duplicate warnings still reflect real data.
export const handlers = [
  http.post('*/api/ai/suggest', async ({ request }) => {
    const { text, source_lang } = (await request.json()) as { text: string; source_lang?: string }
    const japanese = source_lang ? source_lang === 'ja' : /[\u3040-\u30ff\u3400-\u9fff]/.test(text)
    const japaneseText = japanese ? text : `【モック】「${text}」の日本語訳`
    await delay(600)
    const duplicates: SimilarEntry[] = await findDuplicates(japaneseText).catch(() => [])
    const tags: TagWithCount[] = await listTags().catch(() => [])
    // A real AI picks the fitting scenes; the mock just takes the first tag.
    const scenes = tags.slice(0, 1)

    // English input comes back as the first expression, as the real AI is asked to do.
    const inputExpression = {
      english_text: text,
      formality: 'neutral' as const,
      nuance: '【モック】入力した英語そのもの',
      example_sentence: text,
      example_translation: japaneseText,
      vocabulary: text
        .split(/\s+/)
        .map((w) => w.replace(/^[^A-Za-z]+|[^A-Za-z]+$/g, ''))
        .filter((w) => /^[A-Za-z-]+$/.test(w))
        .map((w) => word(w, w.toLowerCase(), 'word', `【モック】${w}の意味`, 'A2')),
    }

    const body: SuggestResponse = {
      japanese_text: japaneseText,
      expressions: [
        ...(japanese ? [] : [inputExpression]),
        {
          english_text: "He's getting on my nerves.",
          formality: 'casual',
          nuance: `【モック】「${text}」のカジュアルな言い方。苛立ちが溜まっている感じ`,
          example_sentence: 'That guy is really getting on my nerves lately.',
          example_translation: 'あいつ最近マジでむかつくんだよね',
          vocabulary: [
            {
              surface: 'getting on my nerves',
              headword: "get on someone's nerves",
              kind: 'idiom',
              part_of_speech: 'phrase',
              meaning_ja: '【モック】人をイライラさせる',
              cefr: 'B2',
            },
            word('He', 'he', 'pronoun', '彼', 'A1'),
            word('getting', 'get', 'verb', '〜になる', 'A1'),
            word('nerves', 'nerve', 'noun', '神経', 'B1'),
          ],
        },
        {
          english_text: "He's so annoying.",
          formality: 'neutral',
          nuance: '【モック】一般的で角が立ちにくい言い方',
          example_sentence: "Honestly, he's so annoying when he does that.",
          example_translation: '正直、彼がそれをやるとマジでむかつく',
          vocabulary: [
            word('so', 'so', 'adverb', 'とても', 'A1'),
            word('annoying', 'annoying', 'adjective', '【モック】うっとうしい', 'A2'),
          ],
        },
        {
          english_text: 'He really pisses me off.',
          formality: 'slang',
          nuance: '【モック】かなり強めの口語。親しい相手限定',
          example_sentence: 'He really pisses me off sometimes.',
          example_translation: 'あいつ時々ほんとムカつく',
          vocabulary: [
            {
              surface: 'pisses me off',
              headword: 'piss someone off',
              kind: 'idiom',
              part_of_speech: 'phrase',
              meaning_ja: '【モック】人を怒らせる',
              cefr: 'C1',
            },
            word('really', 'really', 'adverb', '本当に', 'A1'),
          ],
        },
      ],
      duplicate_candidates: duplicates,
      model: 'mock',
      usage: { input_tokens: 0, output_tokens: 0 },
      scene_tags: scenes.map((t) => t.name),
      suggested_tag_ids: scenes.map((t) => t.id),
    }
    return HttpResponse.json(body)
  }),
  http.post('*/api/ai/word', async ({ request }) => {
    const { text } = (await request.json()) as { text: string }
    await delay(600)
    const japanese = /[\u3040-\u30ff\u3400-\u9fff]/.test(text)
    // A real AI picks the natural English for Japanese input; the mock just makes one up.
    const headword = japanese ? 'mockword' : text.trim().toLowerCase()
    const known = await listVocab({ query: headword }).catch(() => undefined)
    const body: WordDescription = {
      headword,
      kind: headword.includes(' ') ? 'idiom' : 'word',
      cefr: 'B1',
      japanese_text: japanese ? text.trim() : `【モック】${headword}の意味`,
      meanings: [
        { part_of_speech: 'noun', meaning_ja: `【モック】${headword}の意味` },
        { part_of_speech: 'verb', meaning_ja: `【モック】${headword}の別の意味` },
      ],
      explanation: `【モック】「${headword}」の使い方とニュアンスの説明`,
      examples: [
        {
          english_sentence: `I need a ${headword} today.`,
          japanese_translation: '【モック】例文1',
        },
        { english_sentence: `Is the ${headword} ready?`, japanese_translation: '【モック】例文2' },
        {
          english_sentence: `That ${headword} was great.`,
          japanese_translation: '【モック】例文3',
        },
      ],
      vocabulary: [],
      model: 'mock',
      usage: { input_tokens: 0, output_tokens: 0 },
      vocab_id: known?.items.find((i) => i.headword === headword)?.id ?? null,
    }
    return HttpResponse.json(body)
  }),
]
