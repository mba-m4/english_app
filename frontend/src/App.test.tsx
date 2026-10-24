import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import App from './App'
import { getEntry, listEntries } from './api/entries'
import { getSettings } from './api/settings'
import { getStudyBoard, getStudyOverview } from './api/study'
import { listTags } from './api/tags'
import { renderWithQuery } from './test/render'

vi.mock('./api/entries')
vi.mock('./api/study')
vi.mock('./api/settings')
vi.mock('./api/tags')

describe('App', () => {
  it('renders the app heading and the entries page', async () => {
    vi.mocked(listEntries).mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 })

    renderWithQuery(<App />)

    expect(screen.getByRole('heading', { name: '単語帳' })).toBeInTheDocument()
    expect(await screen.findByText(/まだ登録がありません/)).toBeInTheDocument()
  })

  it('renders the entry detail page at /entries/:id', async () => {
    vi.mocked(getEntry).mockResolvedValue({
      id: 42,
      type: 'word',
      japanese_text: '疲れた',
      note: null,
      tags: [],
      expressions: [],
      similar_entries: [],
      created_at: '2026-10-03T09:00:00Z',
      updated_at: '2026-10-03T09:00:00Z',
    })

    renderWithQuery(<App />, { route: '/entries/42' })

    expect(await screen.findByRole('heading', { name: '疲れた' })).toBeInTheDocument()
  })

  it('links to the new entry page from the list', async () => {
    vi.mocked(listEntries).mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 })
    const user = userEvent.setup()
    renderWithQuery(<App />)

    await user.click(screen.getByRole('link', { name: 'フレーズを登録' }))

    expect(await screen.findByRole('heading', { name: '新規登録' })).toBeInTheDocument()
  })

  it('does not show the registration form on the list page', async () => {
    vi.mocked(listEntries).mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 })

    renderWithQuery(<App />)

    await screen.findByText(/まだ登録がありません/)
    expect(screen.queryByLabelText('日本語')).not.toBeInTheDocument()
  })

  it('links to the study page from the bottom tabs', async () => {
    vi.mocked(listEntries).mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 })
    vi.mocked(getStudyOverview).mockResolvedValue({
      total: 1,
      due_count: 0,
      status_counts: { new: 1, weak: 0, learning: 0, almost: 0, mastered: 0 },
      reviews_today: 0,
      daily_goal: 20,
      time_limit_seconds: null,
    })
    const user = userEvent.setup()
    renderWithQuery(<App />)

    const tabs = within(screen.getByRole('navigation', { name: 'メイン' }))
    await user.click(tabs.getByRole('link', { name: '学習' }))

    expect(await screen.findByRole('button', { name: '学習を始める' })).toBeInTheDocument()
  })

  it('links to the settings page from the stats page', async () => {
    vi.mocked(getSettings).mockResolvedValue({
      ai_model: 'claude-haiku-4-5',
      daily_goal: 20,
      time_limit_seconds: null,
      available_models: [],
    })
    const user = userEvent.setup()
    renderWithQuery(<App />, { route: '/stats' })

    await user.click(screen.getByRole('link', { name: '設定' }))

    expect(await screen.findByRole('heading', { name: '設定' })).toBeInTheDocument()
  })

  it('links to the tags page from the list', async () => {
    vi.mocked(listEntries).mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 })
    vi.mocked(listTags).mockResolvedValue([])
    const user = userEvent.setup()
    renderWithQuery(<App />)

    await user.click(screen.getByRole('link', { name: 'タグを管理' }))

    expect(await screen.findByRole('heading', { name: 'タグ' })).toBeInTheDocument()
  })

  it('switches the list between everything, phrases and words', async () => {
    vi.mocked(listEntries).mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 })
    const user = userEvent.setup()
    renderWithQuery(<App />)
    const kinds = within(screen.getByRole('navigation', { name: '種類' }))

    expect(kinds.getByRole('link', { name: 'すべて' })).toHaveAttribute('aria-current', 'page')

    await user.click(kinds.getByRole('link', { name: 'フレーズ' }))
    await waitFor(() =>
      expect(listEntries).toHaveBeenLastCalledWith(expect.objectContaining({ type: 'phrase' })),
    )
    expect(kinds.getByRole('link', { name: 'フレーズ' })).toHaveAttribute('aria-current', 'page')
    expect(kinds.getByRole('link', { name: 'すべて' })).not.toHaveAttribute('aria-current')

    await user.click(kinds.getByRole('link', { name: '単語' }))
    await waitFor(() =>
      expect(listEntries).toHaveBeenLastCalledWith(expect.objectContaining({ type: 'word' })),
    )

    await user.click(kinds.getByRole('link', { name: 'すべて' }))
    await waitFor(() =>
      expect(listEntries).toHaveBeenLastCalledWith(expect.objectContaining({ type: undefined })),
    )
  })

  it('marks the current bottom tab', async () => {
    vi.mocked(getStudyBoard).mockResolvedValue({
      columns: { not_yet: [], learning: [], remembered: [] },
    })
    vi.mocked(listTags).mockResolvedValue([])
    renderWithQuery(<App />, { route: '/board' })

    const tabs = within(screen.getByRole('navigation', { name: 'メイン' }))
    expect(tabs.getByRole('link', { name: 'ボード' })).toHaveAttribute('aria-current', 'page')
    expect(tabs.getByRole('link', { name: '単語帳' })).not.toHaveAttribute('aria-current')
    expect(screen.queryByRole('navigation', { name: '種類' })).not.toBeInTheDocument()
  })

  it('links to the kanban board from the bottom tabs', async () => {
    vi.mocked(listEntries).mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 })
    vi.mocked(listTags).mockResolvedValue([])
    vi.mocked(getStudyBoard).mockResolvedValue({
      columns: { not_yet: [], learning: [], remembered: [] },
    })
    const user = userEvent.setup()
    renderWithQuery(<App />)

    const tabs = within(screen.getByRole('navigation', { name: 'メイン' }))
    await user.click(tabs.getByRole('link', { name: 'ボード' }))

    expect(await screen.findByRole('heading', { name: '覚えたボード' })).toBeInTheDocument()
  })
})
