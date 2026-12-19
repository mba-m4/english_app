import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { listPrompts, submitEssay } from '../api/ielts'
import { essay, prompt } from '../test/ieltsFixtures'
import { renderWithQuery } from '../test/render'
import { EssayWritePage } from './EssayWritePage'

vi.mock('../api/ielts')

const DRAFT_KEY = 'ielts-draft-7'

function setup() {
  renderWithQuery(
    <Routes>
      <Route path="/ielts/:part/write/:promptId" element={<EssayWritePage />} />
      <Route path="/ielts/essays/:id" element={<p>essay page</p>} />
    </Routes>,
    { route: '/ielts/writing_task2/write/7' },
  )
  return userEvent.setup()
}

beforeEach(() => {
  vi.mocked(listPrompts).mockResolvedValue([prompt])
  vi.mocked(submitEssay).mockResolvedValue(essay)
})

afterEach(() => {
  localStorage.clear()
  vi.resetAllMocks()
  vi.restoreAllMocks()
})

describe('EssayWritePage', () => {
  it('shows the task with the exam time and a live word count', async () => {
    const user = setup()

    expect(await screen.findByText(prompt.prompt)).toBeInTheDocument()
    expect(screen.getByRole('timer')).toHaveTextContent('残り 40:00')
    expect(screen.getByRole('status', { name: '語数' })).toHaveTextContent('0 / 250語')

    await user.type(screen.getByRole('textbox', { name: 'エッセイ' }), "I don't agree with this.")

    expect(screen.getByRole('status', { name: '語数' })).toHaveTextContent('5 / 250語')
  })

  it('keeps a draft to come back to', async () => {
    localStorage.setItem(DRAFT_KEY, 'Saved earlier.')
    const user = setup()

    const box = await screen.findByRole('textbox', { name: 'エッセイ' })
    expect(box).toHaveValue('Saved earlier.')
    await user.type(box, ' More')
    expect(localStorage.getItem(DRAFT_KEY)).toBe('Saved earlier. More')
  })

  it('asks before handing in an essay under the word count', async () => {
    const confirm = vi.spyOn(window, 'confirm').mockReturnValue(false)
    const user = setup()
    await user.type(await screen.findByRole('textbox', { name: 'エッセイ' }), 'Too short.')

    await user.click(screen.getByRole('button', { name: '提出する' }))

    expect(confirm).toHaveBeenCalledWith(expect.stringContaining('250語'))
    expect(submitEssay).not.toHaveBeenCalled()
  })

  it('hands the essay in, clears the draft and opens it', async () => {
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    const user = setup()
    await user.type(await screen.findByRole('textbox', { name: 'エッセイ' }), 'My essay.')

    await user.click(screen.getByRole('button', { name: '提出する' }))

    await waitFor(() =>
      expect(submitEssay).toHaveBeenCalledWith(
        expect.objectContaining({ prompt_id: 7, text: 'My essay.' }),
      ),
    )
    expect(await screen.findByText('essay page')).toBeInTheDocument()
    expect(localStorage.getItem(DRAFT_KEY)).toBeNull()
  })
})
