import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { backupUrl, getSettings, updateSettings } from '../api/settings'
import { renderWithQuery } from '../test/render'
import type { AppSettings } from '../types/settings'
import { SettingsPage } from './SettingsPage'

vi.mock('../api/settings')

const SETTINGS: AppSettings = {
  ai_model: 'claude-haiku-4-5',
  daily_goal: 20,
  time_limit_seconds: null,
  available_models: [
    { id: 'claude-haiku-5-5', label: 'Haiku 5.5（速い・低コスト）' },
    { id: 'claude-sonnet-5-5', label: 'Sonnet 5.5（高品質・高コスト）' },
    { id: 'gemini-3.1-flash-lite', label: 'Gemini 3.1 Flash-Lite（Google・低コスト）' },
    { id: 'claude-haiku-4-5', label: 'Haiku 4.5（旧モデル）' },
  ],
}

beforeEach(() => {
  vi.mocked(getSettings).mockResolvedValue(SETTINGS)
  vi.mocked(backupUrl).mockReturnValue('http://localhost:8000/api/settings/backup')
})

afterEach(() => {
  vi.resetAllMocks()
})

describe('SettingsPage', () => {
  it('links back to the その他 menu', async () => {
    renderWithQuery(<SettingsPage />)

    expect(await screen.findByRole('link', { name: /その他/ })).toHaveAttribute('href', '/more')
  })

  it('shows the current model and daily goal', async () => {
    renderWithQuery(<SettingsPage />)

    expect(await screen.findByRole('radio', { name: /Haiku 4\.5/ })).toBeChecked()
    expect(screen.getByRole('radio', { name: /Sonnet/ })).not.toBeChecked()
    expect(screen.getByLabelText('1日の学習目標（問）')).toHaveValue(20)
  })

  it('saves the changed model and goal', async () => {
    vi.mocked(updateSettings).mockResolvedValue({
      ...SETTINGS,
      ai_model: 'claude-sonnet-5-5',
      daily_goal: 30,
    })
    const user = userEvent.setup()
    renderWithQuery(<SettingsPage />)

    await user.click(await screen.findByRole('radio', { name: /Sonnet/ }))
    const goal = screen.getByLabelText('1日の学習目標（問）')
    await user.clear(goal)
    await user.type(goal, '30')
    await user.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() =>
      expect(updateSettings).toHaveBeenCalledWith({
        ai_model: 'claude-sonnet-5-5',
        daily_goal: 30,
        time_limit_seconds: null,
      }),
    )
    expect(await screen.findByText('保存しました')).toBeInTheDocument()
  })

  it('saves any model the backend offers, such as Gemini', async () => {
    vi.mocked(updateSettings).mockResolvedValue({ ...SETTINGS, ai_model: 'gemini-3.1-flash-lite' })
    const user = userEvent.setup()
    renderWithQuery(<SettingsPage />)

    await user.click(await screen.findByRole('radio', { name: /Gemini 3\.1 Flash-Lite/ }))
    await user.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() =>
      expect(updateSettings).toHaveBeenCalledWith(
        expect.objectContaining({ ai_model: 'gemini-3.1-flash-lite' }),
      ),
    )
  })

  it('saves Haiku 5.5', async () => {
    vi.mocked(updateSettings).mockResolvedValue({ ...SETTINGS, ai_model: 'claude-haiku-5-5' })
    const user = userEvent.setup()
    renderWithQuery(<SettingsPage />)

    await user.click(await screen.findByRole('radio', { name: /Haiku 5\.5/ }))
    await user.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() =>
      expect(updateSettings).toHaveBeenCalledWith(
        expect.objectContaining({ ai_model: 'claude-haiku-5-5' }),
      ),
    )
  })

  it('shows and saves the per-question time limit', async () => {
    vi.mocked(updateSettings).mockResolvedValue({ ...SETTINGS, time_limit_seconds: 5 })
    const user = userEvent.setup()
    renderWithQuery(<SettingsPage />)

    const limit = await screen.findByLabelText('1問の制限時間')
    expect(limit).toHaveDisplayValue('無制限')
    expect(Array.from((limit as HTMLSelectElement).options).map((o) => o.textContent)).toEqual([
      '3秒',
      '5秒',
      '7秒',
      '10秒',
      '無制限',
    ])

    await user.selectOptions(limit, '5秒')
    await user.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() =>
      expect(updateSettings).toHaveBeenCalledWith(
        expect.objectContaining({ time_limit_seconds: 5 }),
      ),
    )
  })

  it('saves unlimited as null', async () => {
    vi.mocked(getSettings).mockResolvedValue({ ...SETTINGS, time_limit_seconds: 7 })
    vi.mocked(updateSettings).mockResolvedValue(SETTINGS)
    const user = userEvent.setup()
    renderWithQuery(<SettingsPage />)

    const limit = await screen.findByLabelText('1問の制限時間')
    expect(limit).toHaveDisplayValue('7秒')
    await user.selectOptions(limit, '無制限')
    await user.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() =>
      expect(updateSettings).toHaveBeenCalledWith(
        expect.objectContaining({ time_limit_seconds: null }),
      ),
    )
  })

  it('rejects a goal below 1 without saving', async () => {
    const user = userEvent.setup()
    renderWithQuery(<SettingsPage />)

    const goal = await screen.findByLabelText('1日の学習目標（問）')
    await user.clear(goal)
    await user.type(goal, '0')
    await user.click(screen.getByRole('button', { name: '保存' }))

    expect(await screen.findByText('1〜1000の整数を入力してください')).toBeInTheDocument()
    expect(updateSettings).not.toHaveBeenCalled()
  })

  it('links to the database backup download', async () => {
    renderWithQuery(<SettingsPage />)

    expect(await screen.findByRole('link', { name: 'バックアップをダウンロード' })).toHaveAttribute(
      'href',
      'http://localhost:8000/api/settings/backup',
    )
  })

  it('offers the word book export and import', async () => {
    renderWithQuery(<SettingsPage />)

    expect(await screen.findByRole('link', { name: '単語帳をエクスポート' })).toBeInTheDocument()
    expect(screen.getByLabelText('単語帳ファイルを読み込む')).toBeInTheDocument()
  })
})
