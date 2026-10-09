import { Route, Routes } from 'react-router'
import { EntriesPage } from './pages/EntriesPage'
import { EntryDetailPage } from './pages/EntryDetailPage'

function App() {
  return (
    <div className="min-h-screen bg-stone-50 text-stone-900">
      <header className="border-b border-stone-200 bg-white">
        <div className="mx-auto max-w-3xl px-4 py-3">
          <h1 className="text-lg font-semibold">英単語＆フレーズ帳</h1>
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-4 py-6">
        <Routes>
          <Route path="/" element={<EntriesPage />} />
          <Route path="/entries/:id" element={<EntryDetailPage />} />
        </Routes>
      </main>
    </div>
  )
}

export default App
