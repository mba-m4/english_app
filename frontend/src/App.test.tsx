import { screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import App from './App'
import { getEntry, listEntries } from './api/entries'
import { renderWithQuery } from './test/render'

vi.mock('./api/entries')

describe('App', () => {
  it('renders the app heading and the entries page', async () => {
    vi.mocked(listEntries).mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 })

    renderWithQuery(<App />)

    expect(screen.getByRole('heading', { name: '英単語＆フレーズ帳' })).toBeInTheDocument()
    expect(await screen.findByText(/まだ登録がありません/)).toBeInTheDocument()
  })

  it('renders the entry detail page at /entries/:id', async () => {
    vi.mocked(getEntry).mockResolvedValue({
      id: 42,
      type: 'word',
      japanese_text: '疲れた',
      note: null,
      expressions: [],
      created_at: '2026-10-03T09:00:00Z',
      updated_at: '2026-10-03T09:00:00Z',
    })

    renderWithQuery(<App />, { route: '/entries/42' })

    expect(await screen.findByRole('heading', { name: '疲れた' })).toBeInTheDocument()
  })
})
