import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../api/client'
import { importWordbook, wordbookExportUrl } from '../api/wordbook'
import { renderWithQuery } from '../test/render'
import { WordbookSection } from './WordbookSection'

vi.mock('../api/wordbook')

const jsonFile = (content: string) =>
  new File([content], 'wordbook.json', { type: 'application/json' })

beforeEach(() => {
  vi.mocked(wordbookExportUrl).mockReturnValue('http://localhost:8000/api/wordbook/export')
})

afterEach(() => {
  vi.resetAllMocks()
})

describe('WordbookSection', () => {
  it('links to the word book export', () => {
    renderWithQuery(<WordbookSection />)

    expect(screen.getByRole('link', { name: '単語帳をエクスポート' })).toHaveAttribute(
      'href',
      'http://localhost:8000/api/wordbook/export',
    )
  })

  it('imports a chosen file and reports what was added and skipped', async () => {
    vi.mocked(importWordbook).mockResolvedValue({ created: 2, skipped: ['疲れた'] })
    const user = userEvent.setup()
    renderWithQuery(<WordbookSection />)

    await user.upload(
      screen.getByLabelText('単語帳ファイルを読み込む'),
      jsonFile('{"version": 1, "entries": []}'),
    )

    await waitFor(() => expect(importWordbook).toHaveBeenCalledWith({ version: 1, entries: [] }))
    const status = await screen.findByRole('status')
    expect(status).toHaveTextContent('2件を追加しました')
    expect(status).toHaveTextContent('登録済みのためスキップ: 疲れた')
  })

  it('says so when the file is not JSON', async () => {
    const user = userEvent.setup()
    renderWithQuery(<WordbookSection />)

    await user.upload(screen.getByLabelText('単語帳ファイルを読み込む'), jsonFile('not json'))

    expect(await screen.findByRole('alert')).toHaveTextContent('JSONファイルとして読めませんでした')
    expect(importWordbook).not.toHaveBeenCalled()
  })

  it('shows the server error when the word book is invalid', async () => {
    vi.mocked(importWordbook).mockRejectedValue(
      new ApiError(422, 'VALIDATION_ERROR', 'リクエストの形式が正しくありません'),
    )
    const user = userEvent.setup()
    renderWithQuery(<WordbookSection />)

    await user.upload(screen.getByLabelText('単語帳ファイルを読み込む'), jsonFile('{}'))

    expect(await screen.findByRole('alert')).toHaveTextContent('リクエストの形式が正しくありません')
  })
})
