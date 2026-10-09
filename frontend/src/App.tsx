import { EntriesPage } from './pages/EntriesPage'

function App() {
  return (
    <div className="min-h-screen bg-stone-50 text-stone-900">
      <header className="border-b border-stone-200 bg-white">
        <div className="mx-auto max-w-3xl px-4 py-3">
          <h1 className="text-lg font-semibold">英単語＆フレーズ帳</h1>
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-4 py-6">
        <EntriesPage />
      </main>
    </div>
  )
}

export default App
