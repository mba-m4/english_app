import { screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderWithQuery } from '../test/render'
import { IeltsPage } from './IeltsPage'

describe('IeltsPage', () => {
  it('lays the course out by skill and part, General Training', () => {
    renderWithQuery(<IeltsPage />)

    expect(screen.getByRole('heading', { name: 'IELTS' })).toBeInTheDocument()
    expect(screen.getByText(/General Training/)).toBeInTheDocument()
    const writing = screen.getByRole('region', { name: 'Writing' })
    expect(within(writing).getByText('Task 1')).toBeInTheDocument()
    expect(within(writing).getByText(/手紙/)).toBeInTheDocument()
    expect(within(writing).getByText('Task 2')).toBeInTheDocument()
    for (const skill of ['Reading', 'Listening', 'Speaking']) {
      expect(screen.getByRole('region', { name: skill })).toBeInTheDocument()
    }
    expect(
      within(screen.getByRole('region', { name: 'Speaking' })).getByText('Part 3'),
    ).toBeInTheDocument()
  })

  it('marks the parts not built yet instead of linking them', () => {
    renderWithQuery(<IeltsPage />)

    const writing = screen.getByRole('region', { name: 'Writing' })
    expect(within(writing).getAllByText('準備中').length).toBeGreaterThan(0)
    expect(within(writing).queryByRole('link')).toBeNull()
  })
})
