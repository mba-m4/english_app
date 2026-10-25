import { screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { renderWithQuery } from '../test/render'
import { MorePage } from './MorePage'

describe('MorePage', () => {
  it('links to the less used screens', () => {
    renderWithQuery(<MorePage />)

    expect(screen.getByRole('link', { name: /翻訳したフレーズ/ })).toHaveAttribute(
      'href',
      '/entries',
    )
    expect(screen.getByRole('link', { name: /シーン（タグ）の管理/ })).toHaveAttribute(
      'href',
      '/tags',
    )
    expect(screen.getByRole('link', { name: /設定/ })).toHaveAttribute('href', '/settings')
  })
})
