import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ProgressRing } from './ProgressRing'

describe('ProgressRing', () => {
  it('shows the share remembered and names every learning state', () => {
    render(<ProgressRing counts={{ new: 2, forgotten: 1, learning: 1, remembered: 4 }} />)

    expect(
      screen.getByRole('img', {
        name: '覚えた 50%（未学習 2・覚えていない 1・覚えかけ 1・覚えた 4）',
      }),
    ).toBeInTheDocument()
    expect(screen.getByText('50%')).toBeInTheDocument()
  })

  it('draws nothing for a section without words', () => {
    const { container } = render(
      <ProgressRing counts={{ new: 0, forgotten: 0, learning: 0, remembered: 0 }} />,
    )

    expect(container).toBeEmptyDOMElement()
  })
})
