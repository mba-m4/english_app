import { screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { getTodayMenu } from '../api/today'
import { renderWithQuery } from '../test/render'
import type { TodayMenu as Menu } from '../types/today'
import { TodayMenu } from './TodayMenu'

vi.mock('../api/today')

const menu: Menu = {
  minutes: 30,
  total_minutes: 28,
  items: [
    {
      key: 'words',
      title: '単語',
      detail: '期限の来た復習 12語',
      minutes: 8,
      to: '/study',
      done: true,
      hint: null,
    },
    {
      key: 'lesson',
      title: '英文法',
      detail: '第1章 1. 文型と語順',
      minutes: 10,
      to: '/lessons/1',
      done: false,
      hint: 'Claude Desktop で「英文法の講義を作って」と頼むと、この講義が書かれます',
    },
    {
      key: 'review',
      title: '今週の振り返り',
      detail: '弱点を確かめて、来週の重点を決める',
      minutes: 10,
      to: null,
      done: false,
      hint: 'Claude Desktop で「今週の振り返りをして」と頼みます',
    },
  ],
}

afterEach(() => {
  vi.resetAllMocks()
})

describe('TodayMenu', () => {
  it('lists what to do today in order, with the time it takes and how far it has got', async () => {
    vi.mocked(getTodayMenu).mockResolvedValue(menu)
    renderWithQuery(<TodayMenu />)

    await screen.findByText(/1 \/ 3 完了/)
    const section = screen.getByRole('region', { name: '今日のメニュー' })
    expect(section).toHaveTextContent('目安 28分')
    const items = within(section).getAllByRole('listitem')
    expect(within(items[0]).getByText('単語')).toBeInTheDocument()
    expect(within(items[1]).getByText('英文法')).toBeInTheDocument()
    expect(within(items[2]).getByText('今週の振り返り')).toBeInTheDocument()
    expect(within(items[0]).getByText('完了')).toBeInTheDocument()
    expect(within(items[0]).getByRole('link')).toHaveAttribute('href', '/study')
    expect(within(items[1]).getByRole('link')).toHaveAttribute('href', '/lessons/1')
    expect(items[1]).toHaveTextContent('英文法の講義を作って')
  })

  it('shows a Claude Desktop step without a link', async () => {
    vi.mocked(getTodayMenu).mockResolvedValue(menu)
    renderWithQuery(<TodayMenu />)

    const section = await screen.findByRole('region', { name: '今日のメニュー' })
    const items = await within(section).findAllByRole('listitem')
    expect(within(items[2]).queryByRole('link')).toBeNull()
    expect(items[2]).toHaveTextContent('今週の振り返りをして')
  })

  it('celebrates a finished day', async () => {
    vi.mocked(getTodayMenu).mockResolvedValue({
      ...menu,
      items: menu.items.map((i) => ({ ...i, done: true })),
    })
    renderWithQuery(<TodayMenu />)

    expect(await screen.findByText('今日のメニューはすべて完了')).toBeInTheDocument()
  })
})
