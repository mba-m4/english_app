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

  it('keeps a single moved word visible in a large section', () => {
    const { container } = render(
      <ProgressRing counts={{ new: 254, forgotten: 0, learning: 0, remembered: 1 }} />,
    )

    expect(screen.getByRole('img', { name: /^覚えた 1%未満（/ })).toBeInTheDocument()
    expect(screen.getByText('1%未満')).toBeInTheDocument()
    const remembered = container.querySelector('circle[stroke="var(--color-remembered)"]')
    const visible = Number(remembered?.getAttribute('stroke-dasharray')?.split(' ')[0])
    expect(visible).toBeGreaterThanOrEqual(4)
  })

  it('marks a section without words as 未登録 instead of a percentage', () => {
    render(<ProgressRing counts={{ new: 0, forgotten: 0, learning: 0, remembered: 0 }} />)

    expect(screen.getByRole('img', { name: '未登録（まだ単語がありません）' })).toBeInTheDocument()
    expect(screen.getByText('未登録')).toBeInTheDocument()
    expect(screen.queryByText(/%/)).toBeNull()
  })
})
