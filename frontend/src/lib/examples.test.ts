import { describe, expect, it } from 'vitest'
import type { VocabDetail } from '../types/vocab'
import { SOURCE_LABELS, examplesOf, splitHighlight } from './examples'

const dread: VocabDetail = {
  id: 7,
  kind: 'word',
  headword: 'dread',
  cefr: 'B2',
  meanings: [{ id: 1, meaning_ja: 'ひどく嫌がる', part_of_speech: '動詞' }],
  tags: [],
  recall_state: 'learning',
  contexts: [
    {
      id: 1,
      english_sentence: "I'm really dreading tomorrow's work.",
      japanese_translation: '明日の仕事がすごく憂鬱だ。',
      source: 'chat',
      conversation_id: 3,
    },
    {
      id: 2,
      english_sentence: 'I dread Mondays.',
      japanese_translation: '月曜が嫌でたまらない。',
      source: 'mcp',
      conversation_id: null,
    },
  ],
  occurrences: [
    {
      expression_id: 31,
      english_text: 'I dread Mondays.',
      entry_id: 12,
      japanese_text: '月曜まじ無理',
      meaning_ja: null,
      examples: [
        {
          english_sentence: 'I dread going back to the office.',
          japanese_translation: '会社に戻るのが憂鬱だ',
        },
      ],
    },
  ],
}

describe('examplesOf', () => {
  it('puts every sentence in one list: own sentences first, AI examples last, no repeats', () => {
    expect(examplesOf(dread).map((e) => [e.english, e.japanese, e.source, e.link ?? null])).toEqual(
      [
        ["I'm really dreading tomorrow's work.", '明日の仕事がすごく憂鬱だ。', 'chat', '/chat/3'],
        ['I dread Mondays.', '月曜が嫌でたまらない。', 'mcp', null],
        // The same sentence from a translation is not shown twice.
        ['I dread going back to the office.', '会社に戻るのが憂鬱だ', 'example', '/entries/12'],
      ],
    )
  })

  it('links a diary sentence to its diary', () => {
    const diary = {
      id: 3,
      english_sentence: 'I dread the dentist.',
      japanese_translation: '歯医者が憂鬱だ。',
      source: 'diary' as const,
      conversation_id: null,
      diary_id: 9,
    }

    const [first] = examplesOf({ ...dread, contexts: [diary] })

    expect([first.source, first.link]).toEqual(['diary', '/diary/9'])
  })

  it('labels an essay sentence IELTS and links it to its essay, kept like a diary one', () => {
    const essay = {
      id: 4,
      english_sentence: 'Starting school early has drawbacks.',
      japanese_translation: '早く学校を始めることには欠点がある。',
      source: 'essay' as const,
      conversation_id: null,
      essay_id: 12,
    }

    const [first] = examplesOf({ ...dread, contexts: [essay] })

    expect([first.source, first.link]).toEqual(['essay', '/ielts/essays/12'])
    expect(SOURCE_LABELS.essay).toBe('IELTS')
  })

  it('links a translated phrase to its translation', () => {
    const [phrase] = examplesOf({ ...dread, contexts: [] })

    expect(phrase).toMatchObject({
      english: 'I dread Mondays.',
      japanese: '月曜まじ無理',
      source: 'phrase',
      link: '/entries/12',
    })
  })
})

describe('examplesOf with translations that only mention the word in their examples', () => {
  const grab: VocabDetail = {
    ...dread,
    headword: 'grab',
    contexts: [],
    occurrences: [
      {
        expression_id: 40,
        english_text: 'Hold on a sec.',
        entry_id: 20,
        japanese_text: 'ちょっと待って',
        meaning_ja: null,
        examples: [
          {
            english_sentence: 'Hold on, I need to grab my keys.',
            japanese_translation: '鍵取ってくる',
          },
        ],
      },
    ],
  }

  it('leaves out translated sentences without the word', () => {
    expect(examplesOf(grab).map((e) => e.english)).toEqual(['Hold on, I need to grab my keys.'])
  })

  it('keeps them all when none has the word in a form it can spot (went for go)', () => {
    const go = { ...grab, headword: 'go' }
    expect(examplesOf(go)).toHaveLength(2)
  })

  it('always keeps chat sentences: they were registered for this word', () => {
    const chat = {
      ...grab,
      contexts: [
        {
          id: 3,
          english_sentence: 'I went home.',
          japanese_translation: '帰った',
          source: 'chat' as const,
          conversation_id: null,
        },
      ],
    }
    expect(examplesOf(chat).map((e) => e.english)).toEqual([
      'I went home.',
      'Hold on, I need to grab my keys.',
    ])
  })
})

describe('splitHighlight', () => {
  it('marks the word, also when inflected', () => {
    expect(splitHighlight("I'm really dreading it.", 'dread')).toEqual([
      "I'm really ",
      'dreading',
      ' it.',
    ])
    expect(splitHighlight('She makes tea.', 'make')).toEqual(['She ', 'makes', ' tea.'])
  })

  it('marks an idiom as written', () => {
    expect(splitHighlight('I totally freaked out.', 'freak out')).toEqual([
      'I totally ',
      'freaked out',
      '.',
    ])
  })

  it('leaves a sentence without the word alone', () => {
    expect(splitHighlight('Nothing here.', 'dread')).toEqual(['Nothing here.'])
  })
})
