import { Link } from 'react-router'
import { PageHeader } from '../components/TileGrid'

export function NotFoundPage() {
  return (
    <div className="space-y-4">
      <PageHeader title="ページが見つかりません" />
      <p className="text-muted">URLが間違っているか、ページが移動した可能性があります。</p>
      <Link to="/" className="inline-block text-accent hover:underline">
        ホームへ戻る
      </Link>
    </div>
  )
}
