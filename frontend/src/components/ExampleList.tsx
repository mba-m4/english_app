import { useState } from 'react'
import { Link } from 'react-router'
import { examplesOf, SOURCE_LABELS, splitHighlight, type Example } from '../lib/examples'
import type { VocabDetail } from '../types/vocab'
import { SpeakButton } from './SpeakButton'

/** The sentence with the word in bold. */
function Marked({ sentence, headword }: { sentence: string; headword: string }) {
  const [before, word, after] = splitHighlight(sentence, headword)
  if (word === undefined) return <>{sentence}</>
  return (
    <>
      {before}
      <strong className="font-bold text-accent-strong not-italic">{word}</strong>
      {after}
    </>
  )
}

function SourceLabel({ example, links }: { example: Example; links: boolean }) {
  const label = SOURCE_LABELS[example.source]
  const className = 'shrink-0 rounded-full bg-line-soft px-2 py-0.5 text-[11px] text-muted'
  return links && example.link ? (
    <Link to={example.link} className={`${className} hover:bg-accent-soft hover:text-accent`}>
      {label}
    </Link>
  ) : (
    <span className={className}>{label}</span>
  )
}

/**
 * Every sentence of a word as one list of examples, wherever it was registered from (chat,
 * Claude, translation, AI example): each can be read aloud, the word is in bold, and where it
 * came from is only a small label. `limit` shows that many with the rest behind a button;
 * `links` lets the label open the conversation or translation (off during a quiz).
 */
export function ExampleList({
  vocab,
  limit,
  links = true,
  heading: Heading = 'h3',
}: {
  vocab: VocabDetail
  limit?: number
  links?: boolean
  heading?: 'h3' | 'h4'
}) {
  const [open, setOpen] = useState(false)
  const examples = examplesOf(vocab)
  if (examples.length === 0) return null
  const shown = limit && !open ? examples.slice(0, limit) : examples
  const hidden = examples.length - shown.length

  return (
    <section aria-label="例文" className="space-y-2">
      <Heading className="text-sm font-bold text-ink-soft">例文</Heading>
      <ul aria-label="例文" className="space-y-3">
        {shown.map((example) => (
          <li key={example.english} className="flex items-start gap-2">
            <SpeakButton text={example.english} />
            <div className="min-w-0 flex-1 space-y-0.5">
              <p className="font-serif text-[15px] break-words">
                <Marked sentence={example.english} headword={vocab.headword} />
              </p>
              <p className="text-sm text-muted">{example.japanese}</p>
            </div>
            <SourceLabel example={example} links={links} />
          </li>
        ))}
      </ul>
      {hidden > 0 && (
        <button
          type="button"
          onClick={() => setOpen(true)}
          className="text-sm text-accent hover:underline"
        >
          ほかの例文（{hidden}件）
        </button>
      )}
    </section>
  )
}
