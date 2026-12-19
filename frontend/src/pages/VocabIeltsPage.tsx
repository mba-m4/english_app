import { useQuery } from '@tanstack/react-query'
import { listTopics } from '../api/ielts'
import { getStudyProgress } from '../api/study'
import { ProgressLegend } from '../components/ProgressRing'
import { ErrorAlert, PageHeader, TileGrid } from '../components/TileGrid'
import { NO_WORDS } from '../lib/recall'

/** The twelve IELTS topics, each a slice of the word book Claude fills with words. */
export function VocabIeltsPage() {
  const topics = useQuery({ queryKey: ['ielts-topics'], queryFn: listTopics })
  const progress = useQuery({ queryKey: ['study-progress'], queryFn: getStudyProgress }).data

  return (
    <div className="space-y-5">
      <div className="space-y-1">
        <PageHeader title="IELTS 話題別" back={{ to: '/words', label: '単語帳' }} />
        <p className="text-sm text-muted">IELTS によく出る12の話題の語彙。学習テストもこの単位で</p>
      </div>
      {topics.isError && <ErrorAlert error={topics.error} />}
      {topics.data && topics.data.every((t) => t.count === 0) && (
        <p className="rounded-2xl border border-dashed border-line p-4 text-sm text-muted">
          {
            'まだ語彙がありません。Claude Desktop で「IELTS の語彙を用意して」と頼むと、話題ごとに単語と例文が入ります。'
          }
        </p>
      )}
      {topics.data && <ProgressLegend />}
      {topics.data && (
        <TileGrid
          tiles={topics.data.map((topic) => ({
            to: `/vocab?tag_id=${topic.id}`,
            title: topic.name,
            detail: `${topic.english}・${topic.count}語`,
            progress: progress && (progress.tags[topic.id] ?? NO_WORDS),
          }))}
        />
      )}
    </div>
  )
}
