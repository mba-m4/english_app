import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import App from './App'
import { getEntry, listEntries } from './api/entries'
import { getSettings } from './api/settings'
import { getStudyOverview, getStudyStats } from './api/study'
import { listTags } from './api/tags'
import { getVocab, getVocabOverview } from './api/vocab'
import { renderWithQuery } from './test/render'
import { hungryDetail, overview } from './test/vocabFixtures'

vi.mock('./api/diary')
vi.mock('./api/today')
vi.mock('./api/entries')
vi.mock('./api/study')
vi.mock('./api/settings')
vi.mock('./api/tags')
vi.mock('./api/vocab')

describe('App', () => {
  it('tells the user when a page does not exist and links home', () => {
    renderWithQuery(<App />, { route: '/no-such-page' })

    expect(screen.getByRole('heading', { name: 'ページが見つかりません' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'ホームへ戻る' })).toHaveAttribute('href', '/')
  })

  it('opens on the courses, the word book one tap away', async () => {
    vi.mocked(getVocabOverview).mockResolvedValue(overview)
    const user = userEvent.setup()

    renderWithQuery(<App />)

    expect(screen.getByRole('heading', { name: '英語アプリ' })).toBeInTheDocument()
    await user.click(screen.getByRole('link', { name: /^単語/ }))
    expect(screen.getByRole('heading', { name: '単語帳' })).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: /すべての単語/ })).toBeInTheDocument()
    expect(listEntries).not.toHaveBeenCalled()
  })

  it('keeps the translated phrases at /entries', async () => {
    vi.mocked(listEntries).mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 })

    renderWithQuery(<App />, { route: '/entries' })

    expect(screen.getByRole('heading', { name: '翻訳したフレーズ' })).toBeInTheDocument()
    expect(await screen.findByText(/まだ登録がありません/)).toBeInTheDocument()
    expect(screen.queryByRole('navigation', { name: '種類' })).not.toBeInTheDocument()
  })

  it('renders a word explanation at /vocab/:id', async () => {
    vi.mocked(getVocab).mockResolvedValue(hungryDetail)
    vi.mocked(listTags).mockResolvedValue([])

    renderWithQuery(<App />, { route: '/vocab/5' })

    expect(await screen.findByRole('heading', { name: 'hungry' })).toBeInTheDocument()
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

  it('opens translation from the word book tile', async () => {
    vi.mocked(getVocabOverview).mockResolvedValue(overview)
    const user = userEvent.setup()
    renderWithQuery(<App />, { route: '/words' })

    await user.click(screen.getByRole('link', { name: /翻訳する/ }))

    expect(await screen.findByRole('heading', { name: '翻訳' })).toBeInTheDocument()
  })

  it('does not show the registration form on the list page', async () => {
    vi.mocked(listEntries).mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 })

    renderWithQuery(<App />, { route: '/entries' })

    await screen.findByText(/まだ登録がありません/)
    expect(screen.queryByLabelText('翻訳する文')).not.toBeInTheDocument()
  })

  it('links to the study page from the bottom tabs', async () => {
    vi.mocked(getVocabOverview).mockResolvedValue(overview)
    vi.mocked(getStudyOverview).mockResolvedValue({
      total: 1,
      due_count: 0,
      status_counts: { new: 1, forgotten: 0, learning: 0, remembered: 0 },
      reviews_today: 0,
      daily_goal: 20,
      time_limit_seconds: null,
      session_size: 20,
      auto_explanation: 'missed',
    })
    const user = userEvent.setup()
    renderWithQuery(<App />)

    const tabs = within(screen.getByRole('navigation', { name: 'メイン' }))
    await user.click(tabs.getByRole('link', { name: '学習' }))

    expect(await screen.findByRole('button', { name: '学習を始める' })).toBeInTheDocument()
  })

  it('opens the settings from its own bottom tab, and the old その他 link still lands there', async () => {
    vi.mocked(getSettings).mockResolvedValue({
      ai_model: 'claude-haiku-4-5',
      daily_goal: 20,
      time_limit_seconds: null,
      session_size: 20,
      auto_explanation: 'missed',
      daily_minutes: 30,
      available_models: [],
      api_keys: [],
    })
    const user = userEvent.setup()
    renderWithQuery(<App />, { route: '/more' })

    expect(await screen.findByRole('heading', { name: '設定' })).toBeInTheDocument()
    const tabs = within(screen.getByRole('navigation', { name: 'メイン' }))
    expect(tabs.getByRole('link', { name: '設定' })).toHaveAttribute('aria-current', 'page')
    await user.click(tabs.getByRole('link', { name: '統計' }))
    expect(screen.queryByRole('link', { name: '設定を開く' })).not.toBeInTheDocument()
  })

  it('links to the tags page from the list', async () => {
    vi.mocked(listEntries).mockResolvedValue({ items: [], total: 0, page: 1, page_size: 20 })
    vi.mocked(listTags).mockResolvedValue([])
    const user = userEvent.setup()
    renderWithQuery(<App />, { route: '/entries' })

    await user.click(screen.getByRole('link', { name: 'タグを管理' }))

    expect(await screen.findByRole('heading', { name: 'タグ' })).toBeInTheDocument()
  })

  it('marks the current bottom tab and has no board tab', async () => {
    vi.mocked(getStudyStats).mockResolvedValue({
      total_reviews: 0,
      reviews_today: 0,
      accuracy: null,
      streak_days: 0,
      mastered_ratio: 0,
      weak_words: [],
    })
    renderWithQuery(<App />, { route: '/stats' })

    const tabs = within(screen.getByRole('navigation', { name: 'メイン' }))
    expect(tabs.getAllByRole('link').map((l) => l.textContent)).toEqual([
      'ホーム',
      'AIと話す',
      '学習',
      '統計',
      '設定',
    ])
    expect(tabs.getByRole('link', { name: '統計' })).toHaveAttribute('aria-current', 'page')
    expect(tabs.getByRole('link', { name: 'ホーム' })).not.toHaveAttribute('aria-current')
  })
})
