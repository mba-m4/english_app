import { Link } from 'react-router'
import { PageHeader } from '../components/TileGrid'

const LINKS = [
  { to: '/entries', title: '翻訳したフレーズ', detail: 'これまでに調べたフレーズの一覧' },
  { to: '/tags', title: 'シーン（タグ）の管理', detail: '追加・名前の変更・削除' },
  { to: '/settings', title: '設定', detail: 'AIモデル・学習目標・バックアップ' },
]

export function MorePage() {
  return (
    <div className="space-y-5">
      <PageHeader title="その他" back={{ to: '/', label: 'ホーム' }} />
      <ul className="divide-y divide-line-soft border-y border-line">
        {LINKS.map((link) => (
          <li key={link.to}>
            <Link to={link.to} className="block py-4 hover:text-accent">
              <span className="block font-bold">{link.title}</span>
              <span className="block text-sm text-muted">{link.detail}</span>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}
