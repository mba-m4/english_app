import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { getStudyProgress } from '../api/study'
import { getVocabOverview } from '../api/vocab'
import { ProgressLegend } from '../components/ProgressRing'
import { NO_WORDS } from '../lib/recall'
import { ErrorAlert, PageHeader, TileGrid } from '../components/TileGrid'

export function VocabScenesPage() {
  const overview = useQuery({ queryKey: ['vocab-overview'], queryFn: getVocabOverview })
  const tags = overview.data?.tags.filter((tag) => tag.kind !== 'ielts')
  const progress = useQuery({ queryKey: ['study-progress'], queryFn: getStudyProgress }).data

  return (
    <div className="space-y-5">
      <PageHeader title="シーン別" back={{ to: '/words', label: '単語帳' }} />
      {overview.isError && <ErrorAlert error={overview.error} />}
      {tags && tags.length === 0 && (
        <p className="text-muted">
          シーンがまだありません。シーン（タグ）を作ると、ここに並びます。
        </p>
      )}
      {tags && tags.length > 0 && <ProgressLegend />}
      {tags && (
        <TileGrid
          tiles={tags.map((tag) => ({
            to: `/vocab?tag_id=${tag.id}`,
            title: tag.name,
            detail: `${tag.count}件`,
            progress: progress && (progress.tags[tag.id] ?? NO_WORDS),
          }))}
        />
      )}
      <Link to="/tags" className="inline-block text-sm text-accent hover:underline">
        シーンを管理
      </Link>
    </div>
  )
}
