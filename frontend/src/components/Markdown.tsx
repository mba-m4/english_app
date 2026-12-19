import ReactMarkdown, { type Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'

// Lessons' own headings sit under the page title.
const components: Components = {
  h1: ({ children }) => <h3 className="mt-8 text-xl font-bold">{children}</h3>,
  h2: ({ children }) => (
    <h3 className="mt-8 border-b border-line pb-1 text-lg font-bold">{children}</h3>
  ),
  h3: ({ children }) => <h4 className="mt-5 font-bold text-ink-soft">{children}</h4>,
  p: ({ children }) => <p className="mt-3 leading-relaxed">{children}</p>,
  ul: ({ children }) => <ul className="mt-3 list-disc space-y-1 pl-5">{children}</ul>,
  ol: ({ children }) => <ol className="mt-3 list-decimal space-y-1 pl-5">{children}</ol>,
  strong: ({ children }) => <strong className="font-bold text-accent-strong">{children}</strong>,
  blockquote: ({ children }) => (
    <blockquote className="mt-3 rounded-xl bg-line-soft px-4 py-2 font-serif">
      {children}
    </blockquote>
  ),
  code: ({ children }) => <code className="rounded bg-line-soft px-1 font-serif">{children}</code>,
  table: ({ children }) => (
    <div className="mt-3 overflow-x-auto">
      <table className="w-full border-collapse text-sm">{children}</table>
    </div>
  ),
  th: ({ children }) => (
    <th className="border border-line bg-line-soft px-2 py-1.5 text-left whitespace-nowrap">
      {children}
    </th>
  ),
  td: ({ children }) => <td className="border border-line px-2 py-1.5 align-top">{children}</td>,
}

/** Lesson text written by Claude: headings, lists, bold, tables. */
export function Markdown({ children }: { children: string }) {
  return (
    <ReactMarkdown remarkPlugins={[remarkGfm]} components={components}>
      {children}
    </ReactMarkdown>
  )
}
