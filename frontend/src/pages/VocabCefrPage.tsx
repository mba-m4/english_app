import { useQuery } from '@tanstack/react-query'
import { getVocabOverview } from '../api/vocab'
import { ErrorAlert, PageHeader, TileGrid, type Tile } from '../components/TileGrid'
import { CEFR_LABELS } from '../lib/cefr'
import { CEFR_LEVELS } from '../types/vocab'

export function VocabCefrPage() {
  const overview = useQuery({ queryKey: ['vocab-overview'], queryFn: getVocabOverview })
  const counts = overview.data?.cefr

  const tiles: Tile[] = [
    ...CEFR_LEVELS.map((level) => ({
      to: `/vocab?cefr=${level}`,
      mark: level,
      title: CEFR_LABELS[level],
      detail: counts ? `${counts[level]}件` : '',
    })),
    {
      to: '/vocab?cefr=none',
      mark: '?',
      title: '未判定',
      detail: counts ? `${counts.none}件` : '',
    },
  ]

  return (
    <div className="space-y-5">
      <PageHeader title="CEFR別" back={{ to: '/', label: 'ホーム' }} />
      {overview.isError && <ErrorAlert error={overview.error} />}
      <TileGrid tiles={tiles} />
    </div>
  )
}
