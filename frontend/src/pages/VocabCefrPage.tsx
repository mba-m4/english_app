import { useQuery } from '@tanstack/react-query'
import { getStudyProgress } from '../api/study'
import { getVocabOverview } from '../api/vocab'
import { ProgressLegend } from '../components/ProgressRing'
import { ErrorAlert, PageHeader, TileGrid, type Tile } from '../components/TileGrid'
import { CEFR_LABELS } from '../lib/cefr'
import { CEFR_LEVELS } from '../types/vocab'

export function VocabCefrPage() {
  const overview = useQuery({ queryKey: ['vocab-overview'], queryFn: getVocabOverview })
  const counts = overview.data?.cefr
  const progress = useQuery({ queryKey: ['study-progress'], queryFn: getStudyProgress }).data

  const tiles: Tile[] = [
    ...CEFR_LEVELS.map((level) => ({
      to: `/vocab?cefr=${level}`,
      mark: level,
      title: CEFR_LABELS[level],
      detail: counts ? `${counts[level]}件` : '',
      progress: progress?.cefr[level],
    })),
    {
      to: '/vocab?cefr=none',
      mark: '?',
      title: '未判定',
      detail: counts ? `${counts.none}件` : '',
      progress: progress?.cefr.none,
    },
  ]

  return (
    <div className="space-y-5">
      <PageHeader title="CEFR別" back={{ to: '/words', label: '単語帳' }} />
      {overview.isError && <ErrorAlert error={overview.error} />}
      <ProgressLegend />
      <TileGrid tiles={tiles} />
    </div>
  )
}
