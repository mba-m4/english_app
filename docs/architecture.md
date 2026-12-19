# アーキテクチャと読み方ガイド

このアプリのコードを**どこから読めばいいか・どこを変えればいいか**をまとめた地図です（2026-12-19 時点）。
設計の経緯や「なぜそう決めたか」は [design.html](design.html)（11-25 まで）と [history.md](history.md)、学習の仕組みの仕様は [curriculum.md](curriculum.md)、これからやることは [roadmap.md](roadmap.md) を見てください。

> コードが大きくなってきたので、ルーターの入れ子・設定の分割・DI・機能別フォルダ・コメントの追加などの**リファクタリングを計画中**です（[roadmap.md](roadmap.md) の 5）。この地図はリファクタリングのあとで書き直します。

---

## 1. 全体像（30秒で）

```mermaid
flowchart LR
  subgraph Mac["Mac（Docker / Colima）"]
    FE["frontend<br/>React + Vite<br/>:5173"]
    BE["backend<br/>FastAPI<br/>:8000"]
    DB[("SQLite<br/>backend/dev.db")]
    EMB["埋め込みモデル<br/>（fastembed・ローカル）"]
  end
  Phone["スマホ / PC の<br/>ブラウザ"] -->|"http://…:5173<br/>（家の Wi-Fi / Tailscale）"| FE
  FE -->|"/api/* を中継（Vite proxy）"| BE
  BE --> DB
  BE --> EMB
  BE -->|"HTTPS"| AI["Claude API / Gemini API"]
  CD["Claude Desktop"] -->|"stdio"| MCP["mcp/<br/>MCP サーバー"]
  MCP -->|"/api/* を呼ぶ（単語・日記・講義・問題・採点…）"| BE
```

- **frontend**（`frontend/`）：画面。React で作ったシングルページアプリ。データは全部 `/api/...` から取る。
- **backend**（`backend/`）：API サーバー。データの保存、学習の計算（間隔反復）、AI の呼び出しをする。
- **mcp**（`mcp/`）：Claude Desktop からアプリを操作する別プログラム。単語の登録、日記の添削、講義・確認問題・語彙の作成、エッセイの採点などを、backend の API を呼んで保存する。**講義や添削の中身を書くのは Claude Desktop（サブスク）**で、アプリは保存して見せるだけ。
- データは **SQLite のファイル1つ**（`backend/dev.db`）。
- AI は **backend からだけ**呼ぶ（API キーをブラウザに出さないため）。

---

## 2. backend（Python / FastAPI）

### 層の分け方

```mermaid
flowchart TB
  R["api/（ルーター）<br/>URL ↔ 関数。入力の検証と依存の受け渡しだけ"]
  S["services/（ロジック）<br/>保存・検索・学習の計算・AI への依頼"]
  M["models/（テーブル）<br/>SQLAlchemy の ORM クラス"]
  SC["schemas/（入出力の型）<br/>Pydantic。API の JSON の形"]
  L["services/llm/（AI の差し込み口）<br/>LlmClient ＝ port、各社 ＝ adapter"]
  C["core/<br/>設定・DB接続・エラー・今日の日付"]
  R --> S --> M
  R -.使う.-> SC
  S -.使う.-> SC
  S --> L
  R -.-> C
  S -.-> C
```

| フォルダ | 役割 | 例 |
|---|---|---|
| `app/main.py` | アプリの組み立て（ルーター登録、CORS、エラー処理） | — |
| `app/api/` | **薄い**ルーター。ロジックは書かない | `vocab.py` の `POST /api/vocab` は `vocab_service.register_word` を呼ぶだけ |
| `app/services/` | **本体**。ここを読めば何をしているかわかる | `study_service.py`（学習）、`vocab_service.py`（単語帳）、`chat_service.py`（AIと話す） |
| `app/services/llm/` | AI 会社の違いを吸収する層 | `base.py`（共通の型）、`anthropic_llm.py` / `gemini_llm.py` / `mock_llm.py`、`factory.py`（モデル名→どれを使うか） |
| `app/models/` | DB のテーブル定義 | `vocab.py`（単語・意味・例文）、`study.py`（学習状態・解答履歴）、`chat.py`（会話） |
| `app/schemas/` | API の入出力の形（Pydantic） | `study.py` の `BoardCard`、`settings.py` の `SettingsRead` |
| `app/core/` | 共通部品 | `config.py`（環境変数）、`clock.py`（「今日」。テストで差し替える） |
| `app/data/` | 最初に登録するデータ | `curriculum.py`（英文法の目次78講義・IELTS のパート・IELTS の12話題。[curriculum.md](curriculum.md) から生成） |
| `alembic/versions/` | DB の変更履歴（マイグレーション） | テーブルを変えたら1ファイル増える |
| `tests/` | pytest（約570本）。**機能ごとの使い方の見本**にもなる | `test_chat_api.py` を読むと会話 API の動きがわかる |

### クリーンアーキテクチャか？

**部分的にそう、全体としては「よくある3層＋AI だけヘキサゴナル」**です。

- ✅ **層は分かれている**：ルーター（入口）→ サービス（ロジック）→ モデル（DB）。ルーターにロジックを書かない、を守っています。
- ✅ **AI 部分はポート＆アダプター（ヘキサゴナル）**：機能側は `LlmClient` という共通の型だけを知っていて、Claude か Gemini かモックかは `factory.py` が決めます。会社を足すときはアダプターを1つ書くだけです。テストでは偽物（`tests/fakes.py`）を差し込みます。
- ❌ **ドメイン層やリポジトリ層はない**：サービスが SQLAlchemy を直接使って DB を読み書きします。厳密なクリーンアーキテクチャ（ドメインが DB を知らない）ではありません。個人アプリの規模ではこの方が読みやすく、変更も速いので、意図的にそうしています。

### 依存性注入（DI）
FastAPI の `Depends` を使っています。テストで差し替える主なもの：
- `get_db`（DB セッション）、`get_today`（今日の日付）、`get_llm_factory`（AI）、`get_embedder`（埋め込み）、`get_key_checker`（API キー確認）

---

## 3. frontend（TypeScript / React）

| フォルダ | 役割 |
|---|---|
| `src/App.tsx` | ルーティング（URL → ページ）と下のタブ |
| `src/pages/` | **1つの URL に1つのページ**。画面の入口はここ |
| `src/components/` | ページから使う部品（`WordBoard.tsx` ＝ボード、`study/QuizRunner.tsx` ＝出題画面 など） |
| `src/api/` | backend を呼ぶ関数（`fetch` の薄い包み）。URL はここにしか書かない |
| `src/types/` | API の JSON の型。backend の `schemas/` と対応 |
| `src/lib/` | 画面に関係ない純粋な処理（並べ替え・検索・読み上げなど）。単体テストしやすい |
| `src/test/`, `src/mocks/` | テスト用の部品・ブラウザ内の偽 AI（MSW） |

- **サーバーのデータは TanStack Query で持つ**（`useQuery` / `useMutation`）。キャッシュの名前（queryKey）の主なもの：
  `vocab-overview`, `vocab-item`, `study-board`, `study-overview`, `study-progress`, `study-stats`, `settings`, `chat`, `chat-conversations`, `tags`。
  何かを保存したら、関係するキーを `invalidateQueries` して画面を更新しています。
- **画面の状態は URL にも持つ**：単語帳の範囲（`?cefr=B1&tag_id=2`）は `lib/slice.ts` が URL と相互変換します。
- 見た目は Tailwind CSS。色やフォントの決まりは `src/index.css` の `@theme`。

### ページ一覧（URL → ファイル）

| URL | ファイル | 中身 |
|---|---|---|
| `/` | `pages/HomePage.tsx`（＋`components/TodayMenu.tsx`） | 今日のメニューと4つのコース |
| `/words` | `pages/WordsHomePage.tsx` | 単語帳のタイル（すべて・今日・CEFR別・シーン別・熟語・IELTS 話題別） |
| `/vocab` | `pages/VocabListPage.tsx` → `components/WordBoard.tsx` | ボード／一覧、検索、並べ替え |
| `/vocab/:id` | `pages/VocabDetailPage.tsx` | 単語の詳細、学習状況、例文、AIの解説、IELTS の話題 |
| `/vocab/cefr`, `/vocab/scenes`, `/vocab/ielts` | `VocabCefrPage` / `VocabScenesPage` / `VocabIeltsPage` | 範囲を選ぶタイル |
| `/study` | `pages/StudyPage.tsx` → `components/study/*` | 単語の学習テスト（設定 → 出題 → 結果） |
| `/grammar` | `pages/GrammarPage.tsx` | 英文法の目次（次の講義、今日の復習、▲▼で並べ替え） |
| `/grammar/review` | `pages/ExercisePages.tsx` の `GrammarReviewPage` | 文法の復習（期限の来た確認問題） |
| `/lessons/:id` | `pages/LessonPage.tsx`（＋`components/Markdown.tsx`） | 講義（英文法・IELTS 共通）、補足・Q&A、既読 |
| `/lessons/:id/practice` | `pages/ExercisePages.tsx` の `LessonPracticePage` → `components/exercises/ExerciseRunner.tsx` | 確認問題 |
| `/ielts` | `pages/IeltsPage.tsx` | IELTS のパート一覧 |
| `/ielts/:part` | `pages/IeltsPartPage.tsx` | パートの講義・練習のお題・書いたエッセイ |
| `/ielts/:part/write/:promptId` | `pages/EssayWritePage.tsx` | エッセイを書く（タイマー・語数・下書きの自動保存） |
| `/ielts/essays/:id` | `pages/EssayPage.tsx`（＋`components/writing/WritingFeedback.tsx`） | 採点待ち／採点結果 |
| `/diary`, `/diary/:id` | `DiaryListPage` / `DiaryDetailPage`（＋`WritingFeedback`） | 英語日記の一覧・詳細 |
| `/new` | `pages/TranslatePage.tsx` | 翻訳して保存 |
| `/chat`, `/chat/:id` | `pages/ChatPage.tsx` | AIと話す、登録候補カード |
| `/stats` | `pages/StatsPage.tsx` | 統計 |
| `/settings` | `pages/SettingsPage.tsx` | AI とキー、学習の設定（AI解説の自動生成）、単語帳の管理、バックアップ |
| `/search`, `/entries`, `/tags` | 各ページ | 単語検索、翻訳履歴、シーン管理 |

---

## 4. データの形（主なテーブル）

**単語帳**

```mermaid
erDiagram
  entries ||--o{ expressions : "日本語1つに英語の言い方が複数"
  expressions ||--o{ example_sentences : "例文"
  vocab_items ||--o{ vocab_meanings : "意味"
  vocab_items ||--o{ vocab_occurrences : "どのフレーズに出たか"
  expressions ||--o{ vocab_occurrences : ""
  vocab_items ||--o{ vocab_contexts : "例文（chat / mcp / diary / essay）"
  vocab_items ||--|| study_items : "学習状態（SM-2）"
  study_items ||--o{ study_logs : "解答の履歴"
  conversations ||--o{ chat_messages : ""
  chat_messages ||--o{ word_candidates : "AIの登録候補"
  tags }o--o{ entries : ""
  tags }o--o{ vocab_items : "シーン（kind=scene）／IELTS の話題（kind=ielts）"
```

**英語日記・IELTS・英文法**

```mermaid
erDiagram
  diary_entries ||--o{ diary_scores : "IELTS 4観点"
  diary_entries ||--o{ diary_corrections : "直した箇所"
  diary_entries ||--o{ diary_model_notes : "お手本が良い理由"
  diary_entries ||--o{ diary_words : "単語帳に登録した語"
  diary_corrections }o--o| lessons : "当たる文法の講義"
  ielts_prompts ||--o{ ielts_essays : "お題 → 書いたエッセイ（採点は feedback に JSON）"
  ielts_essays ||--o{ ielts_essay_words : ""
  curriculum_chapters ||--o{ lessons : "章（grammar / ielts）→ 講義の枠"
  lessons ||--o{ exercises : "確認問題（間隔反復）"
  exercises ||--o{ exercise_attempts : "解答の記録（弱点の集計）"
```

- **単語帳の本体は `vocab_items`**（単語・熟語）。`entries`/`expressions` は「翻訳の記録」で、単語の出典・例文として使います。日記・エッセイ・Claude Desktop から入った語は `vocab_contexts` に例文が残り、出どころに戻れます。
- 学習状況（未学習／覚えていない／覚えかけ／覚えた）は**保存していません**。`study_items` の間隔・最終学習日から毎回計算します（`services/srs.py` の `recall_state`）。
- **講義は「枠」が先**：`lessons` は目次として最初に登録され（`app/data/curriculum.py`）、`body` が空のあいだは未作成。Claude Desktop が本文を書きます。番号は保存せず、並び順（`position`）から表示のたびに付けます。
- `app_settings` は1行だけのテーブル（AI モデル、目標、問題数、制限時間、AI解説の自動生成、画面で入れた API キー）。

---

## 5. 主な処理の流れ

### 翻訳して保存する
1. `TranslatePage` →（`api/ai.ts`）→ `POST /api/ai/suggest` → `ai_service.suggest_expressions` が AI に「言い方・例文・単語の分解」を1回で頼む（**ここで課金**）
2. 「単語帳に保存」→ `POST /api/entries` → `entry_service.create_entry` → `vocab_service.register_vocabulary` が英文を単語に分けて登録（AI は呼ばない）

### AIと話す → 単語登録
1. `ChatPage` → `POST /api/chat/conversations/{id}/messages` → `chat_service.send_message` が会話全体を AI に渡す。AI は必要なら `propose_words` という道具を呼ぶ → `word_candidates`（候補カード）に保存
2. カードの「登録」→ `POST /api/chat/candidates/{id}/register` → `vocab_service.register_word`（会話の英文を `vocab_contexts` に保存）

### Claude Desktop から（MCP）
MCP サーバーは `mcp/src/english_app_mcp/` にあり、`server.py`（道具の登録と Claude への説明文）→ 機能ごとのファイル（中身）→ `client.py`（backend の API の呼び方）の順に呼びます。

| 機能 | 道具（`server.py`） | 中身 | backend |
|---|---|---|---|
| 単語の登録・修正 | `register_word(s)`, `search_words`, `show_word`, `update_*`, `delete_*` | `tools.py` | `/api/vocab` → `vocab_service`（例文は `source=mcp`） |
| 単語の解説の作り置き | `list_unexplained_words`, `save_explanations` | `tools.py` | `/api/vocab/explanations/pending`, `PUT /api/vocab/{id}/explanation` |
| 英語日記 | `save_diary`, `list_diaries`, `show_diary`, `update_diary`, `delete_diary` | `tools.py` | `/api/diaries` → `diary_service` |
| 英文法・IELTS の講義 | `show_syllabus`, `next_lessons_to_write`, `write_lesson`, `show_lesson`, `add_lesson`, `update_lesson`, `move_lesson`, `delete_lesson`, `add_lesson_note` | `curriculum_tools.py` | `/api/curriculum` → `curriculum_service` |
| 確認問題・弱点 | `add_exercises`, `show_exercises`, `update_exercise`, `delete_exercise`, `show_weak_points` | `curriculum_tools.py` | `/api/curriculum/.../exercises`, `/weak-points` → `exercise_service` |
| IELTS のお題・採点 | `add_writing_prompts`, `list_writing_prompts`, `list_essays`, `show_essay`, `grade_essay` | `ielts_tools.py` | `/api/ielts/prompts`, `/api/ielts/essays` → `ielts_service` |
| 今日の授業・IELTS 語彙 | `show_today_menu`, `show_ielts_topics`, `add_topic_words` | `today_tools.py` | `/api/today` → `today_service`、`/api/ielts/topics` → `ielts_service` |

- 添削・採点で「文法」の直しには、当たる英文法の講義の番号（`lesson_id`）を付けてもらいます。存在しない番号は保存時に捨てます（`diary_service.known_lessons`）。
- MCP は Claude Desktop が Mac の中で起動するプログラム（stdio）なので、ブラウザやスマホの Claude からは使えません。

### 英文法：講義 → 確認問題 → 復習
1. `GrammarPage` → `GET /api/curriculum/courses/grammar` → `curriculum_service.syllabus`（初回は目次を登録）
2. 講義を開く `GET /api/curriculum/lessons/{id}`、「読んだ」`PUT .../read`（アプリの日付で `read_on`）
3. 確認問題 `GET .../lessons/{id}/exercises`（答えは返さない）→ 1問ごとに `POST /api/curriculum/exercises/{id}/attempts` → `exercise_service.answer` が採点し、次に出す日（間違い→翌日、正解→1・3・7・14・30・60日後）を決める
4. 復習 `GET /api/curriculum/exercises/due`、弱点 `GET /api/curriculum/weak-points`（確認問題のミス＋添削の講義番号）

### 今日のメニュー
`HomePage` の `TodayMenu` → `GET /api/today` → `today_service.menu`。AI を使わず、単語の復習期限（`study_service.get_overview`）・期限の来た確認問題・目次の次の講義・IELTS 話題の新しい語・曜日から組み立て（量は `today_service.py` の `WORDS`・`LESSONS`・`TOPIC_WORDS` で固定）、記録から完了を判定します。

### IELTS Writing
お題（Claude Desktop が `add_writing_prompts`）→ `EssayWritePage` で書いて `POST /api/ielts/essays` → Claude Desktop が `grade_essay`（`PUT /api/ielts/essays/{id}/feedback`、採点は JSON で保存、単語は単語帳へ）→ `EssayPage` が日記と同じ `WritingFeedback` で表示。

### 単語の学習テスト
1. `StudyPage` → `POST /api/study/session` → `study_service.build_session`（出題の選び方・選択肢・例文の穴埋め）
2. 1問答えるごとに `POST /api/study/{id}/review` → `study_service.review` → `srs.apply_review`（次の復習日を計算）＋ `study_logs` に記録

---

## 6. 「○○を変えたい」ときはここ

| やりたいこと | 触る場所 |
|---|---|
| AI への指示（プロンプト）を変える | 翻訳：`backend/app/services/ai_service.py` の `SYSTEM_PROMPT`／会話：`chat_service.py` の `SYSTEM_PROMPT`／Claude Desktop：`mcp/src/english_app_mcp/server.py` |
| Claude Desktop への指示（講義の書き方・採点の厳しさ・確認問題の作り方・今日の授業の用意の手順） | `mcp/src/english_app_mcp/server.py` の説明文（`WRITE_LESSON_DESCRIPTION`、`GRADE_ESSAY_DESCRIPTION`、`ADD_EXERCISES_DESCRIPTION`、`SHOW_TODAY_DESCRIPTION` など） |
| 英文法の目次・IELTS の話題 | `docs/curriculum.md` と `backend/app/data/curriculum.py`（目次は初回に DB へ登録。あとからの変更は Claude Desktop かアプリの並べ替えで） |
| 今日のメニューの量・曜日の割り振り | `backend/app/services/today_service.py`（`WORDS`・`LESSONS`・`TOPIC_WORDS`・`DIARY_DAYS`） |
| 確認問題の採点のゆるさ・復習の間隔 | `backend/app/services/exercise_service.py`（`normalize`・`INTERVALS`） |
| 日記・エッセイの採点結果の表示 | `frontend/src/components/writing/WritingFeedback.tsx`（両方で共通） |
| 選べる AI モデルを足す | `backend/app/schemas/settings.py` の `AI_MODEL_OPTIONS`（別の会社なら `services/llm/` にアダプター＋`factory.py`） |
| 復習の間隔の計算を変える | `backend/app/services/srs.py` |
| 出題の選び方・問題の種類 | `backend/app/services/study_service.py`（`build_session`）、画面は `frontend/src/components/study/QuizRunner.tsx` |
| 例文の穴埋め（変化形・熟語の空欄） | `backend/app/services/cloze.py` |
| 選択肢の選び方 | `backend/app/services/distractors.py`（単語帳から）、AIの紛らわしい語は `vocab_items.confusables`（`vocab_service.fill_confusables`） |
| AI解説（単語ごと） | `ai_service.explain_word`（プロンプト）、`vocab_service.explain`（`vocab_items.explanation` に保存）、画面は `components/study/AiExplanation.tsx`。選択肢の意味は `QuizItem.choice_notes` → `ChoiceNotes.tsx` |
| 発音記号 | `ai_service.transcribe_words`、`vocab_service.fill_pronunciations`、表示は `components/Ipa.tsx` |
| ボードの見た目・並べ替え・検索 | `components/WordBoard.tsx`、`lib/boardSort.ts`、`lib/boardSearch.ts` |
| 品詞の一覧 | `backend/app/services/parts_of_speech.py` |
| 色・フォント | `frontend/src/index.css`（`@theme`） |
| 下のタブ | `frontend/src/App.tsx` の `TABS` |
| テーブルに列を足す | `backend/app/models/*.py` を変更 → マイグレーションを作る（下の手順） |
| 読み上げ | `frontend/src/lib/speech.ts` |
| MCP の道具（Claude Desktop から使う機能）や Claude への説明文 | `mcp/src/english_app_mcp/server.py`（道具の定義と説明）、`tools.py`（中身）、`client.py`（API の呼び方） |
| 単語の例文（並び順・重複・太字・どの文を出すか） | `frontend/src/lib/examples.ts`、表示は `components/ExampleList.tsx`（解説カードと単語ページで共通） |

### テーブルを変えるときの手順
1. `backend/app/models/` を変更
2. マイグレーションを自動生成（本物の `dev.db` ではなく、使い捨ての DB に対して行うと安全）：
   ```sh
   cd backend
   export DATABASE_URL=sqlite:////tmp/migration-check.db
   uv run alembic upgrade head          # 使い捨て DB を最新にする
   uv run alembic revision --autogenerate -m "説明"
   unset DATABASE_URL
   ```
3. `uv run pytest`（`tests/test_migrations.py` がモデルとマイグレーションのずれを検出）
4. `docker compose restart backend`（起動時にマイグレーションが自動で走る）

---

## 7. 最初に読むならこの順番

1. `README.md` — 起動とコマンド
2. `frontend/src/App.tsx` — 画面の一覧
3. `frontend/src/pages/WordsHomePage.tsx` → `VocabListPage.tsx` — 小さいページで React＋TanStack Query の書き方を見る
4. `frontend/src/api/client.ts` と `api/vocab.ts` — backend の呼び方
5. `backend/app/api/vocab.py` → `backend/app/services/vocab_service.py` — API → ロジックの流れ
6. `backend/app/models/vocab.py` — データの形
7. `backend/app/services/llm/base.py` → `anthropic_llm.py` → `ai_service.py` — AI の呼び方
8. `backend/app/services/srs.py` → `study_service.py` — 単語の学習の仕組み
9. `backend/app/services/curriculum_service.py` → `exercise_service.py` → `today_service.py` — 英文法の目次・確認問題・今日のメニュー
10. `mcp/src/english_app_mcp/server.py` — Claude Desktop に何をどう頼んでいるか（説明文）
11. 気になる機能のテスト（`backend/tests/test_*.py`、`frontend/src/**/*.test.tsx`）— 使い方の見本

---

## 8. 開発のルール

- **テストを先に書く（TDD）**→ 実装 → 小さいコミット → push。CI（GitHub Actions）で lint・型チェック・テストが走ります。
- 画面の文言は日本語。コードとコメントは英語。
- 1コミットは1つの変更に絞る（レビューしやすくするため）。

## 9. ハマりどころ

- Vite（Docker 内）が古い画面を出し続けたら：`docker compose restart frontend`（ポーリング設定で起きにくくしてあります）
- `prettier --write src` は全体に掛けない（`index.css` を壊してコンテナが落ちたことがある）。変えたファイルだけ整形する
- 依存パッケージを変えたら Docker のボリュームを消して作り直す（README 参照）。足すだけなら `pnpm add` のあと `docker compose exec -T -e CI=true frontend pnpm install --frozen-lockfile` でコンテナ側にも入る
- マイグレーションは本物の `dev.db` に当てる前に、コピーで `upgrade → downgrade → upgrade` を試し、`backend/backups/` にバックアップを取ってから。autogenerate は CHECK 制約の変更と外部キーの名前を拾わないので手で書く
- Claude Desktop は起動したときに MCP の道具を読み込む。道具や説明文を変えたら Cmd+Q で終了して起動し直す
- API キーは `backend/.env` か設定画面に。`frontend/.env` には絶対に入れない
