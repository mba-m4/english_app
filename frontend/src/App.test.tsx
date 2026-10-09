import { screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import App from './App'
import { listEntries } from './api/entries'
import { renderWithQuery } from './test/render'

vi.mock('./api/entries')

describe('App', () => {
  it('renders the app heading and the entries page', async () => {
    vi.mocked(listEntries).mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 })

    renderWithQuery(<App />)

    expect(screen.getByRole('heading', { name: '英単語＆フレーズ帳' })).toBeInTheDocument()
    expect(await screen.findByText(/まだ登録がありません/)).toBeInTheDocument()
  })
})
