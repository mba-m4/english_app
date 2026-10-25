import { useState } from 'react'
import { useNavigate } from 'react-router'

/** Search box that opens the search page; on the search page it just updates the query. */
export function WordSearchBox({ initial = '' }: { initial?: string }) {
  const navigate = useNavigate()
  const [text, setText] = useState(initial)
  return (
    <form
      role="search"
      onSubmit={(e) => {
        e.preventDefault()
        const q = text.trim()
        if (q) navigate(`/search?q=${encodeURIComponent(q)}`)
      }}
    >
      <input
        type="search"
        aria-label="単語を検索"
        placeholder="単語を調べる（英語か日本語）"
        value={text}
        onChange={(e) => setText(e.target.value)}
        className="w-full rounded-full border border-line bg-white px-4 py-2.5 focus:border-accent focus:outline-none"
      />
    </form>
  )
}
