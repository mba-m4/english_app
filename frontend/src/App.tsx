import { Link, Route, Routes } from 'react-router'
import { EntriesPage } from './pages/EntriesPage'
import { EntryDetailPage } from './pages/EntryDetailPage'
import { NewEntryPage } from './pages/NewEntryPage'
import { SettingsPage } from './pages/SettingsPage'
import { StatsPage } from './pages/StatsPage'
import { StudyPage } from './pages/StudyPage'
import { TagsPage } from './pages/TagsPage'

function App() {
  return (
    <div className="min-h-screen bg-stone-50 text-stone-900">
      <header className="border-b border-stone-200 bg-white">
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-3 px-4 py-3">
          <h1 className="text-lg font-semibold">
            <Link to="/">英単語＆フレーズ帳</Link>
          </h1>
          <nav className="flex items-center gap-3">
            <Link to="/tags" className="text-sm font-medium text-emerald-800 hover:underline">
              タグ
            </Link>
            <Link to="/study" className="text-sm font-medium text-emerald-800 hover:underline">
              学習
            </Link>
            <Link to="/stats" className="text-sm font-medium text-emerald-800 hover:underline">
              統計
            </Link>
            <Link to="/settings" className="text-sm font-medium text-emerald-800 hover:underline">
              設定
            </Link>
            <Link
              to="/new"
              className="rounded-md bg-emerald-700 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-800"
            >
              ＋新規登録
            </Link>
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-4 py-6">
        <Routes>
          <Route path="/" element={<EntriesPage />} />
          <Route path="/new" element={<NewEntryPage />} />
          <Route path="/entries/:id" element={<EntryDetailPage />} />
          <Route path="/study" element={<StudyPage />} />
          <Route path="/tags" element={<TagsPage />} />
          <Route path="/stats" element={<StatsPage />} />
          <Route path="/settings" element={<SettingsPage />} />
        </Routes>
      </main>
    </div>
  )
}

export default App
