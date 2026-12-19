import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { deleteDiary, getDiary } from '../api/diary'
import { parkDiary } from '../test/diaryFixtures'
import { renderWithQuery } from '../test/render'
import { DiaryDetailPage } from './DiaryDetailPage'

vi.mock('../api/diary')

function setup() {
  renderWithQuery(
    <Routes>
      <Route path="/diary/:id" element={<DiaryDetailPage />} />
      <Route path="/diary" element={<p>diary list</p>} />
    </Routes>,
    { route: '/diary/4' },
  )
  return userEvent.setup()
}

beforeEach(() => {
  vi.mocked(getDiary).mockResolvedValue(parkDiary)
  vi.stubGlobal('speechSynthesis', { speak: vi.fn(), cancel: vi.fn() })
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.resetAllMocks()
  vi.restoreAllMocks()
})

describe('DiaryDetailPage', () => {
  it('shows the IELTS bands with why', async () => {
    setup()

    const scores = await screen.findByRole('region', { name: 'IELTS 評価' })
    expect(within(scores).getByText('6.0')).toBeInTheDocument()
    const lexical = within(scores).getByRole('listitem', { name: /Lexical Resource/ })
    expect(lexical).toHaveTextContent('5')
    expect(lexical).toHaveTextContent('relax/relaxing の混同')
    expect(scores).toHaveTextContent('過去形と形容詞の形に気をつけよう')
  })

  it('goes diary, correction, how the AI would write it, then the words', async () => {
    setup()

    await screen.findByRole('region', { name: '日記' })
    const headings = screen.getAllByRole('heading', { level: 3 }).map((h) => h.textContent)
    expect(headings).toEqual(['日記', '添削', 'AIが書くなら', '単語'])
  })

  it('marks what was wrong and what it became, and explains each fix', async () => {
    setup()

    const diary = await screen.findByRole('region', { name: '日記' })
    expect(
      within(diary)
        .getAllByRole('deletion')
        .map((d) => d.textContent),
    ).toEqual(['go', 'relax'])
    const correction = screen.getByRole('region', { name: '添削' })
    expect(
      within(correction)
        .getAllByRole('insertion')
        .map((d) => d.textContent),
    ).toEqual(['went', 'relaxing'])
    const fixes = within(correction).getAllByRole('listitem')
    expect(fixes[1]).toHaveTextContent('relax')
    expect(fixes[1]).toHaveTextContent('relaxing')
    expect(fixes[1]).toHaveTextContent('語彙・語法')
    expect(fixes[1]).toHaveTextContent('relax は動詞')
  })

  it('links a grammar fix to the lesson that teaches it', async () => {
    setup()

    const correction = await screen.findByRole('region', { name: '添削' })
    expect(
      within(correction).getByRole('link', { name: /第2章 8\. 過去形と過去進行形/ }),
    ).toHaveAttribute('href', '/lessons/8')
  })

  it('shows the model text with its translation, read aloud on request', async () => {
    setup()

    const model = await screen.findByRole('region', { name: 'AIが書くなら' })
    expect(model).toHaveTextContent('I spent a relaxing afternoon at the park today.')
    expect(model).toHaveTextContent('今日は公園でのんびりした午後を過ごした。')
    expect(within(model).getByRole('button', { name: /を読み上げ/ })).toBeInTheDocument()
  })

  it('says why the AI version reads better than the correction', async () => {
    setup()

    const model = await screen.findByRole('region', { name: 'AIが書くなら' })
    expect(
      within(model)
        .getAllByRole('mark')
        .map((m) => m.textContent),
    ).toEqual(['I spent a relaxing afternoon', 'today'])
    const notes = within(model).getByRole('list', { name: '添削版との違い' })
    const [changed, added] = within(notes).getAllByRole('listitem')
    expect(changed).toHaveTextContent('Today I went to the park.')
    expect(changed).toHaveTextContent('I spent a relaxing afternoon')
    expect(changed).toHaveTextContent('どう過ごしたかまで伝わる')
    expect(added).toHaveTextContent('追加')
    expect(added).toHaveTextContent('文末に置くと流れが自然')
  })

  it('leaves the notes out of a diary saved before they existed', async () => {
    vi.mocked(getDiary).mockResolvedValue({ ...parkDiary, model_notes: undefined })
    setup()

    const model = await screen.findByRole('region', { name: 'AIが書くなら' })
    expect(within(model).queryByRole('list')).toBeNull()
    expect(within(model).queryByRole('mark')).toBeNull()
  })

  it('lists the words used and the ones to learn, each opening the word', async () => {
    setup()

    const words = await screen.findByRole('region', { name: '単語' })
    const used = within(words).getByRole('list', { name: '使った単語' })
    const suggested = within(words).getByRole('list', { name: '覚えたい表現' })
    expect(within(used).getByRole('link', { name: /park/ })).toHaveAttribute('href', '/vocab/11')
    expect(used).toHaveTextContent('公園')
    expect(used).toHaveTextContent('/pɑːrk/')
    expect(within(suggested).getByRole('link', { name: /relaxing/ })).toHaveAttribute(
      'href',
      '/vocab/12',
    )
  })

  it('deletes the diary after confirming', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    vi.mocked(deleteDiary).mockResolvedValue()
    const user = setup()

    await user.click(await screen.findByRole('button', { name: 'この日記を削除' }))

    await waitFor(() => expect(deleteDiary).toHaveBeenCalledWith(4))
    expect(await screen.findByText('diary list')).toBeInTheDocument()
  })

  it('shows an error for an unknown diary', async () => {
    vi.mocked(getDiary).mockRejectedValue(new Error('指定された日記が見つかりません'))
    setup()

    expect(await screen.findByRole('alert')).toHaveTextContent('指定された日記が見つかりません')
  })
})
