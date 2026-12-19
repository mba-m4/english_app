import { useQuery } from '@tanstack/react-query'
import { getStudyProgress } from '../api/study'
import { getVocabOverview, listVocab } from '../api/vocab'
import { ProgressLegend } from '../components/ProgressRing'
import { ErrorAlert, TileGrid, type Tile } from '../components/TileGrid'
import { WordSearchBox } from '../components/WordSearchBox'

/** The word course: the word book as tiles, with search and translating. */
export function WordsHomePage() {
  const overview = useQuery({ queryKey: ['vocab-overview'], queryFn: getVocabOverview })
  const data = overview.data
  const progress = useQuery({ queryKey: ['study-progress'], queryFn: getStudyProgress }).data
  // Only the count is needed; the list itself opens from the tile.
  const today = useQuery({
    queryKey: ['vocab', { added: 'today', pageSize: 1 }],
    queryFn: () => listVocab({ added: 'today', pageSize: 1 }),
  })
  const count = (n: number | undefined, unit: string) => (n === undefined ? '' : `${n}${unit}`)

  const tiles: Tile[] = [
    {
      // Words and idioms alike; the idiom tile below narrows it down.
      to: '/vocab',
      title: 'すべての単語・熟語',
      detail: count(data?.total, '件'),
      progress: progress?.all,
    },
    {
      to: '/vocab?added=today',
      title: '今日登録した単語',
      detail: count(today.data?.total, '語'),
      progress: progress?.added_today,
    },
    { to: '/vocab/cefr', title: 'CEFR別', detail: 'A1〜C2', progress: progress?.all },
    {
      to: '/vocab/scenes',
      title: 'シーン別',
      detail: count(data?.tags.length, 'シーン'),
      progress: progress?.tagged,
    },
    {
      to: '/vocab?kind=idiom',
      title: '熟語・句動詞',
      detail: count(data?.kinds.idiom, '件'),
      progress: progress?.kinds.idiom,
    },
    { to: '/vocab/ielts', title: 'IELTS 話題別', detail: '教育・環境・技術など12の話題' },
    { to: '/new', title: '翻訳する', detail: '調べた英語を単語帳に', accent: true },
  ]

  return (
    <div className="space-y-5">
      <header>
        <h2 className="text-[26px] font-bold tracking-wide">単語帳</h2>
        {data && <p className="text-sm text-muted">{data.total}件の単語と熟語</p>}
      </header>
      <WordSearchBox />
      {overview.isError && <ErrorAlert error={overview.error} />}
      <ProgressLegend />
      <TileGrid tiles={tiles} />
    </div>
  )
}
