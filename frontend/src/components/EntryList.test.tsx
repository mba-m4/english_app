import { render as rtlRender, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactElement } from 'react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import type { EntrySummary } from '../types/entry'
import { EntryList } from './EntryList'

const render = (ui: ReactElement) => rtlRender(<MemoryRouter>{ui}</MemoryRouter>)

const entries: EntrySummary[] = [
  {
    id: 2,
    type: 'phrase',
    japanese_text: 'あいつマジむかつく',
    expression_count: 2,
    first_expression: "He's so annoying.",
    tags: [{ id: 3, name: '感情', color: '#2F6E58' }],
    created_at: '2026-10-11T15:30:00Z',
  },
  {
    id: 1,
    type: 'word',
    japanese_text: '疲れた',
    expression_count: 0,
    first_expression: null,
    tags: [],
    created_at: '2025-12-31T16:00:00Z',
  },
]

describe('EntryList', () => {
  it('renders each entry with its type and expression count', () => {
    render(<EntryList entries={entries} onDelete={vi.fn()} />)

    const items = screen.getAllByRole('listitem')
    expect(items).toHaveLength(2)
    expect(within(items[0]).getByText('あいつマジむかつく')).toBeInTheDocument()
    expect(within(items[0]).getByText('フレーズ')).toBeInTheDocument()
    expect(within(items[0]).getByText("He's so annoying.")).toBeInTheDocument()
    expect(within(items[0]).getByText('ほか1件')).toBeInTheDocument()
    expect(within(items[1]).getByText('単語')).toBeInTheDocument()
    expect(within(items[1]).getByText('英語表現なし')).toBeInTheDocument()
    expect(within(items[1]).queryByText(/ほか/)).not.toBeInTheDocument()
  })

  it('shows the date each entry was added in Japan time', () => {
    render(<EntryList entries={entries} onDelete={vi.fn()} />)

    const items = screen.getAllByRole('listitem')
    expect(within(items[0]).getByText('2026/10/12 追加')).toBeInTheDocument()
    expect(within(items[1]).getByText('2026/1/1 追加')).toBeInTheDocument()
  })

  it('shows the tags of each entry', () => {
    render(<EntryList entries={entries} onDelete={vi.fn()} />)

    const items = screen.getAllByRole('listitem')
    expect(within(items[0]).getByText('感情')).toBeInTheDocument()
  })

  it('links each entry to its detail page', () => {
    render(<EntryList entries={entries} onDelete={vi.fn()} />)

    expect(screen.getByRole('link', { name: 'あいつマジむかつく' })).toHaveAttribute(
      'href',
      '/entries/2',
    )
  })

  it('shows an empty state when there are no entries', () => {
    render(<EntryList entries={[]} onDelete={vi.fn()} />)

    expect(screen.queryByRole('list')).not.toBeInTheDocument()
    expect(screen.getByText(/まだ登録がありません/)).toBeInTheDocument()
  })

  it('calls onDelete with the entry id', async () => {
    const onDelete = vi.fn()
    render(<EntryList entries={entries} onDelete={onDelete} />)

    await userEvent.click(screen.getByRole('button', { name: '「疲れた」を削除' }))

    expect(onDelete).toHaveBeenCalledWith(1)
  })

  it('shows no checkboxes unless selection is enabled', () => {
    render(<EntryList entries={entries} onDelete={vi.fn()} />)

    expect(screen.queryByRole('checkbox')).not.toBeInTheDocument()
  })

  it('shows a checkbox per entry in selection mode and reports toggles', async () => {
    const onToggleSelect = vi.fn()
    render(
      <EntryList
        entries={entries}
        onDelete={vi.fn()}
        selectedIds={new Set([2])}
        onToggleSelect={onToggleSelect}
      />,
    )

    expect(screen.getByRole('checkbox', { name: '「あいつマジむかつく」を選択' })).toBeChecked()
    const tired = screen.getByRole('checkbox', { name: '「疲れた」を選択' })
    expect(tired).not.toBeChecked()

    await userEvent.click(tired)

    expect(onToggleSelect).toHaveBeenCalledWith(1)
  })

  it('shows how well each entry is remembered when recall is given', () => {
    render(
      <EntryList
        entries={entries}
        onDelete={vi.fn()}
        recall={
          new Map([
            [2, { column: 'remembered', retention: 0.964 }],
            [1, { column: 'not_yet', retention: null }],
          ])
        }
      />,
    )

    const items = screen.getAllByRole('listitem')
    expect(within(items[0]).getByText('覚えた')).toBeInTheDocument()
    expect(within(items[0]).getByRole('meter', { name: '記憶 96%' })).toBeInTheDocument()
    expect(within(items[1]).getByText('未学習')).toBeInTheDocument()
    expect(within(items[1]).queryByRole('meter')).not.toBeInTheDocument()
  })
})
