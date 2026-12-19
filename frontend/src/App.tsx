import type { ComponentType, SVGProps } from 'react'
import { Navigate, NavLink, Route, Routes, useLocation } from 'react-router'
import { ChartIcon, ChatIcon, GearIcon, HomeIcon, PlayIcon } from './components/icons'
import { ChatPage } from './pages/ChatPage'
import { DiaryDetailPage } from './pages/DiaryDetailPage'
import { DiaryListPage } from './pages/DiaryListPage'
import { EntriesPage } from './pages/EntriesPage'
import { EntryDetailPage } from './pages/EntryDetailPage'
import { EssayPage } from './pages/EssayPage'
import { GrammarReviewPage, LessonPracticePage } from './pages/ExercisePages'
import { EssayWritePage } from './pages/EssayWritePage'
import { GrammarPage } from './pages/GrammarPage'
import { HomePage } from './pages/HomePage'
import { IeltsPage } from './pages/IeltsPage'
import { IeltsPartPage } from './pages/IeltsPartPage'
import { LessonPage } from './pages/LessonPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { SearchPage } from './pages/SearchPage'
import { TranslatePage } from './pages/TranslatePage'
import { SettingsPage } from './pages/SettingsPage'
import { StatsPage } from './pages/StatsPage'
import { StudyPage } from './pages/StudyPage'
import { TagsPage } from './pages/TagsPage'
import { VocabCefrPage } from './pages/VocabCefrPage'
import { VocabDetailPage } from './pages/VocabDetailPage'
import { VocabListPage } from './pages/VocabListPage'
import { VocabIeltsPage } from './pages/VocabIeltsPage'
import { VocabScenesPage } from './pages/VocabScenesPage'
import { WordsHomePage } from './pages/WordsHomePage'

const TABS: { to: string; label: string; Icon: ComponentType<SVGProps<SVGSVGElement>> }[] = [
  { to: '/', label: 'ホーム', Icon: HomeIcon },
  { to: '/chat', label: 'AIと話す', Icon: ChatIcon },
  { to: '/study', label: '学習', Icon: PlayIcon },
  { to: '/stats', label: '統計', Icon: ChartIcon },
  { to: '/settings', label: '設定', Icon: GearIcon },
]

function BottomTabs() {
  return (
    <nav
      aria-label="メイン"
      className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur"
    >
      <div className="mx-auto grid max-w-3xl grid-cols-5">
        {TABS.map(({ to, label, Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              `flex flex-col items-center gap-0.5 pt-2 pb-3 text-[11px] ${
                isActive ? 'font-bold text-accent' : 'text-muted hover:text-ink'
              }`
            }
          >
            <Icon />
            {label}
          </NavLink>
        ))}
      </div>
    </nav>
  )
}

/**
 * The word board spreads its four columns over a wide screen and the chat puts its list
 * beside the conversation; other pages stay readable.
 */
function isWidePage(pathname: string, search: string): boolean {
  if (pathname === '/chat' || pathname.startsWith('/chat/')) return true
  return pathname === '/vocab' && new URLSearchParams(search).get('view') !== 'list'
}

function App() {
  const { pathname, search } = useLocation()
  const width = isWidePage(pathname, search) ? 'max-w-6xl' : 'max-w-3xl'
  return (
    <div className="min-h-screen bg-white font-sans text-ink">
      <main className={`mx-auto ${width} px-5 pt-6 pb-28`}>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/words" element={<WordsHomePage />} />
          <Route path="/grammar" element={<GrammarPage />} />
          <Route path="/grammar/review" element={<GrammarReviewPage />} />
          <Route path="/lessons/:id" element={<LessonPage />} />
          <Route path="/lessons/:id/practice" element={<LessonPracticePage />} />
          <Route path="/ielts" element={<IeltsPage />} />
          <Route path="/ielts/essays/:id" element={<EssayPage />} />
          <Route path="/ielts/:part" element={<IeltsPartPage />} />
          <Route path="/ielts/:part/write/:promptId" element={<EssayWritePage />} />
          <Route path="/vocab" element={<VocabListPage />} />
          <Route path="/vocab/cefr" element={<VocabCefrPage />} />
          <Route path="/vocab/scenes" element={<VocabScenesPage />} />
          <Route path="/vocab/ielts" element={<VocabIeltsPage />} />
          <Route path="/vocab/:id" element={<VocabDetailPage />} />
          {/* その他 was folded into the 設定 tab; old links still work. */}
          <Route path="/more" element={<Navigate to="/settings" replace />} />
          <Route path="/search" element={<SearchPage />} />
          <Route path="/entries" element={<EntriesPage />} />
          <Route path="/new" element={<TranslatePage />} />
          <Route path="/entries/:id" element={<EntryDetailPage />} />
          <Route path="/study" element={<StudyPage />} />
          <Route path="/chat" element={<ChatPage />} />
          <Route path="/chat/:id" element={<ChatPage />} />
          <Route path="/diary" element={<DiaryListPage />} />
          <Route path="/diary/:id" element={<DiaryDetailPage />} />
          <Route path="/tags" element={<TagsPage />} />
          <Route path="/stats" element={<StatsPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<NotFoundPage />} />
        </Routes>
      </main>
      <BottomTabs />
    </div>
  )
}

export default App
