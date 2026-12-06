import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { ChoiceNotes } from './ChoiceNotes'

describe('ChoiceNotes', () => {
  it('says what each wrong choice is and marks the one picked', () => {
    render(
      <ChoiceNotes
        notes={{ finally: 'ついに', finish: '終える', fine: '元気な' }}
        selected="finally"
      />,
    )

    const list = screen.getByRole('list', { name: 'ほかの選択肢' })
    const picked = within(list).getByText('finally').closest('li')
    expect(picked).toHaveTextContent('ついに')
    expect(picked).toHaveTextContent('あなたの答え')
    expect(within(list).getByText('finish').closest('li')).toHaveTextContent('終える')
    expect(within(list).getByText('finish').closest('li')).not.toHaveTextContent('あなたの答え')
  })

  it('shows nothing without notes', () => {
    const { container } = render(<ChoiceNotes notes={{}} selected={null} />)

    expect(container).toBeEmptyDOMElement()
  })
})
