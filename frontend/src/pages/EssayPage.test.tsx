import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { deleteEssay, getEssay } from '../api/ielts'
import { essay, graded } from '../test/ieltsFixtures'
import { renderWithQuery } from '../test/render'
import { EssayPage } from './EssayPage'

vi.mock('../api/ielts')

function setup() {
  renderWithQuery(
    <Routes>
      <Route path="/ielts/essays/:id" element={<EssayPage />} />
      <Route path="/ielts/:part" element={<p>part page</p>} />
    </Routes>,
    { route: '/ielts/essays/12' },
  )
  return userEvent.setup()
}

afterEach(() => {
  vi.resetAllMocks()
  vi.restoreAllMocks()
})

describe('EssayPage', () => {
  it('waits for Claude to grade, showing what was written', async () => {
    vi.mocked(getEssay).mockResolvedValue(essay)
    setup()

    expect(await screen.findByText(/エッセイを採点して/)).toBeInTheDocument()
    expect(screen.getByText(essay.prompt)).toBeInTheDocument()
    expect(screen.getByText(essay.text)).toBeInTheDocument()
    expect(screen.getByText(/262語・38分/)).toBeInTheDocument()
  })

  it('shows the grading like a diary', async () => {
    vi.mocked(getEssay).mockResolvedValue(graded)
    setup()

    expect(await screen.findByRole('region', { name: 'IELTS 評価' })).toBeInTheDocument()
    for (const name of ['エッセイ', '添削', 'AIが書くなら', '単語']) {
      expect(screen.getByRole('region', { name })).toBeInTheDocument()
    }
    expect(screen.queryByText(/エッセイを採点して/)).toBeNull()
  })

  it('deletes the essay after confirming', async () => {
    vi.mocked(getEssay).mockResolvedValue(graded)
    vi.mocked(deleteEssay).mockResolvedValue()
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    const user = setup()

    await user.click(await screen.findByRole('button', { name: 'このエッセイを削除' }))

    expect(deleteEssay).toHaveBeenCalledWith(12)
    expect(await screen.findByText('part page')).toBeInTheDocument()
  })
})
