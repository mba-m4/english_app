import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { backupUrl, checkApiKey, getSettings, updateSettings } from '../api/settings'
import { renderWithQuery } from '../test/render'
import type { AppSettings } from '../types/settings'
import { SettingsPage } from './SettingsPage'

vi.mock('../api/settings')

const SETTINGS: AppSettings = {
  ai_model: 'claude-haiku-4-5',
  daily_goal: 20,
  time_limit_seconds: null,
  available_models: [
    { id: 'claude-haiku-5-5', label: 'Haiku 5.5（速い・低コスト）', provider: 'anthropic' },
    { id: 'claude-sonnet-5-5', label: 'Sonnet 5.5（高品質・高コスト）', provider: 'anthropic' },
    {
      id: 'gemini-3.1-flash-lite',
      label: 'Gemini 3.1 Flash-Lite（Google・低コスト）',
      provider: 'gemini',
    },
    { id: 'claude-haiku-4-5', label: 'Haiku 4.5（旧モデル）', provider: 'anthropic' },
  ],
  api_keys: [
    {
      provider: 'anthropic',
      label: 'Anthropic（Claude）',
      source: 'app',
      last4: 'ABCD',
      masked: 'sk-ant-••••••••ABCD',
    },
    {
      provider: 'gemini',
      label: 'Google（Gemini）',
      source: 'env',
      last4: '1234',
      masked: 'AIzaSyX••••••••1234',
    },
  ],
}

const NO_GEMINI: AppSettings = {
  ...SETTINGS,
  api_keys: [
    SETTINGS.api_keys[0],
    { ...SETTINGS.api_keys[1], source: null, last4: null, masked: null },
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

  it('saves a model as soon as it is picked', async () => {
    vi.mocked(updateSettings).mockResolvedValue({ ...SETTINGS, ai_model: 'claude-sonnet-5-5' })
    const user = userEvent.setup()
    renderWithQuery(<SettingsPage />)

    await user.click(await screen.findByRole('radio', { name: /Sonnet/ }))

    expect(updateSettings).toHaveBeenCalledWith({ ai_model: 'claude-sonnet-5-5' })
    expect(await screen.findByText('使用中: Sonnet 5.5（高品質・高コスト）')).toBeInTheDocument()
  })

  it('saves a model of another connected provider, such as Gemini', async () => {
    vi.mocked(updateSettings).mockResolvedValue({ ...SETTINGS, ai_model: 'gemini-3.1-flash-lite' })
    const user = userEvent.setup()
    renderWithQuery(<SettingsPage />)

    const gemini = await screen.findByRole('region', { name: 'Google（Gemini）' })
    await user.click(within(gemini).getByRole('radio', { name: /Gemini 3\.1 Flash-Lite/ }))

    expect(updateSettings).toHaveBeenCalledWith({ ai_model: 'gemini-3.1-flash-lite' })
  })

  it('saves the goal with the save button', async () => {
    vi.mocked(updateSettings).mockResolvedValue({ ...SETTINGS, daily_goal: 30 })
    const user = userEvent.setup()
    renderWithQuery(<SettingsPage />)

    const goal = await screen.findByLabelText('1日の学習目標（問）')
    await user.clear(goal)
    await user.type(goal, '30')
    await user.click(screen.getByRole('button', { name: '保存' }))

    await waitFor(() =>
      expect(updateSettings).toHaveBeenCalledWith({ daily_goal: 30, time_limit_seconds: null }),
    )
    expect(await screen.findByText('保存しました')).toBeInTheDocument()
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

  it('groups the models and the key of each connected AI in one card', async () => {
    renderWithQuery(<SettingsPage />)

    const claude = await screen.findByRole('region', { name: 'Anthropic（Claude）' })
    // The key every model in the card uses, masked, and where it comes from.
    expect(within(claude).getByText('sk-ant-••••••••ABCD')).toBeInTheDocument()
    expect(claude).toHaveTextContent('この画面で入れたキー')
    expect(claude).toHaveTextContent('このカードのモデルはすべてこのキーで動きます')
    expect(
      within(claude)
        .getAllByRole('radio')
        .map((r) => r.getAttribute('value')),
    ).toEqual(['claude-haiku-5-5', 'claude-sonnet-5-5', 'claude-haiku-4-5'])
    const gemini = screen.getByRole('region', { name: 'Google（Gemini）' })
    expect(within(gemini).getByText('AIzaSyX••••••••1234')).toBeInTheDocument()
    expect(gemini).toHaveTextContent('backend/.env のキー')
    expect(screen.getByText('使用中: Haiku 4.5（旧モデル）')).toBeInTheDocument()
  })

  it('keeps an AI without a key out of the way until it is added', async () => {
    vi.mocked(getSettings).mockResolvedValue(NO_GEMINI)
    renderWithQuery(<SettingsPage />)

    await screen.findByRole('region', { name: 'Anthropic（Claude）' })
    expect(screen.queryByRole('region', { name: 'Google（Gemini）' })).not.toBeInTheDocument()
    expect(screen.queryByRole('radio', { name: /Gemini/ })).not.toBeInTheDocument()
    const more = screen.getByRole('group', { name: 'ほかのAIを追加' })
    expect(within(more).getByLabelText('Google（Gemini）のAPIキー')).toBeInTheDocument()
  })

  it('saves a new API key and clears the field', async () => {
    vi.mocked(updateSettings).mockResolvedValue(SETTINGS)
    const user = userEvent.setup()
    renderWithQuery(<SettingsPage />)

    const field = await screen.findByLabelText('Anthropic（Claude）のAPIキー')
    expect(field).toHaveAttribute('type', 'password')
    await user.type(field, 'sk-ant-new-key')
    await user.click(screen.getByRole('button', { name: 'Anthropic（Claude）のキーを保存' }))

    expect(updateSettings).toHaveBeenCalledWith({ anthropic_api_key: 'sk-ant-new-key' })
    await waitFor(() => expect(field).toHaveValue(''))
  })

  it('removes a key entered in the app after confirming', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    vi.mocked(updateSettings).mockResolvedValue(SETTINGS)
    const user = userEvent.setup()
    renderWithQuery(<SettingsPage />)

    await user.click(await screen.findByRole('button', { name: 'Anthropic（Claude）のキーを削除' }))

    expect(updateSettings).toHaveBeenCalledWith({ anthropic_api_key: null })
    // A key from .env can't be removed here.
    expect(
      screen.queryByRole('button', { name: 'Google（Gemini）のキーを削除' }),
    ).not.toBeInTheDocument()
  })

  it('checks a key and says whether it works', async () => {
    vi.mocked(checkApiKey).mockResolvedValue({ ok: false, message: 'キーが正しくありません' })
    const user = userEvent.setup()
    renderWithQuery(<SettingsPage />)

    const claude = await screen.findByRole('region', { name: 'Anthropic（Claude）' })
    await user.click(within(claude).getByRole('button', { name: '接続テスト' }))

    expect(checkApiKey).toHaveBeenCalledWith('anthropic')
    expect(await within(claude).findByText('キーが正しくありません')).toBeInTheDocument()
  })

  it('warns when the model in use has lost its key', async () => {
    vi.mocked(getSettings).mockResolvedValue({ ...NO_GEMINI, ai_model: 'gemini-3.1-flash-lite' })
    renderWithQuery(<SettingsPage />)

    expect(await screen.findByRole('alert')).toHaveTextContent('使用中のモデルのキーがありません')
  })
})
