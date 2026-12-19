# english_app

自分専用の英語学習アプリです。自分がふだん使う日本語から単語帳を育て、英文法と IELTS（General Training）をコース別に学べます。
講義・問題・添削・採点の多くは **Claude Desktop（サブスク）が MCP 経由で作って保存**するので、アプリの API 料金はほとんどかかりません。

ホームは「今日のメニュー」と4つのコースです。

- **今日のメニュー**：今日やることを上から順に（単語40語 → 文法の復習 → 英文法の講義2つ → IELTS 語彙15語 → 日記（月水金）→ Writing Task 2（毎日）→ 週の振り返り（日曜））。アプリが記録から自動で組み、終わったらチェックが付く
- **単語**：翻訳・AIと話す・Claude Desktop・日記から単語が自動でたまる単語帳。CEFR別・シーン別・IELTS 話題別のタイル、ボード、間隔反復の学習テスト（4択・入力・穴埋め・聞き取り・発話など）
- **英文法**：A2〜C1 の78講義の目次。講義は Claude Desktop が目次の順に書き、講義ごとの確認問題（選択・穴埋め・誤文訂正・並べ替え・書き換え）を解く。間違えた問題は間隔を空けて再出題
- **IELTS**：パート別に「講義 → 練習 → 振り返り」。今は Writing Task 2（40分タイマーで書いて提出 → Claude Desktop が採点）
- **英語日記**：Claude Desktop で添削・IELTS の観点で採点し、アプリで振り返る（日記 → 添削 → AIが書くなら → 単語）
- そのほか：翻訳、AIと話す、統計、設定（AI のモデルと API キー、学習の設定、バックアップ）

## ドキュメント

| 知りたいこと | 見る場所 |
|---|---|
| **これからやること・残作業・リファクタリングの計画** | [docs/roadmap.md](docs/roadmap.md) |
| コードの地図（どこに何があるか・どこを変えればいいか・読む順番） | [docs/architecture.md](docs/architecture.md) |
| 学習の仕組みの仕様（目次・確認問題・今日のメニュー・弱点の評価） | [docs/curriculum.md](docs/curriculum.md) |
| 開発の経緯（いつ何を作ったか） | [docs/history.md](docs/history.md) |
| Claude Desktop 用の MCP サーバー（使える道具と頼み方） | [mcp/README.md](mcp/README.md) |
| 案内（記録がどこに残っているか） | [docs/README.md](docs/README.md) |

## 構成

| | 技術 |
|---|---|
| backend | Python 3.12 / FastAPI / SQLAlchemy / Alembic / SQLite、uv で管理 |
| frontend | React 19 / TypeScript / Vite / TanStack Query / Tailwind CSS v4、pnpm で管理 |
| AI | Anthropic Claude / Google Gemini（設定画面でモデルを選択。会話は Claude のみ） |
| mcp | Claude Desktop 用の MCP サーバー（Python / MCP SDK、uv で管理） |

## 起動（Docker）

```sh
colima start          # Docker が動いていなければ
docker compose up --build
```

- アプリ：http://localhost:5173
- API：http://localhost:8000（起動時に DB マイグレーションも実行されます）
- スマホ（同じ Wi-Fi）：`http://<Mac の IP>:5173`。IP は `ipconfig getifaddr en0` で確認できます。画面は `/api` を Vite のプロキシ経由でバックエンドに送るので、追加の設定は不要です。

### 外出先から使う（Tailscale）

Mac とスマホを Tailscale（自分の端末だけをつなぐ VPN）でつなぐと、外のモバイル回線からも同じアプリを開けます。アプリはインターネットに公開されません。

1. Mac とスマホ（Android は Google Play、iPhone は App Store の「Tailscale」）に入れ、同じアカウントでログインする
2. スマホで `http://<Mac の Tailscale の IP（100.x.x.x）>:5173` を開く（MagicDNS の `○○.ts.net` の名前でも開けます）
3. Mac はスリープさせない（電源につないでいるときはスリープしない設定）。ログイン時に Docker を自動で起動するには `brew services start colima`。コンテナは Docker が起動すると自動で立ち上がります

依存パッケージを変えたあとは、古い依存が残らないようにボリュームを消してから起動し直してください。

```sh
docker compose down
docker volume rm english_app_frontend-node-modules english_app_backend-venv
docker compose up --build
```

## AI と API キー

設定画面で選んだモデルに応じて、Claude（`ANTHROPIC_API_KEY`）か Gemini（`GEMINI_API_KEY`）を呼びます。選んだモデルのキーが空のあいだ（開発時）は、バックエンドがサンプル単語帳（`backend/app/mock_data/sample_wordbook.json`）を使った**モックAI**で答えます。モックの答えには「【モック】」が付きます。本番相当の環境（`APP_ENV` が development 以外）では、キーがないとエラーになります。

本物の AI を使うには、**設定画面の「APIキー」にキーを貼り付けて保存**するのが簡単です（「接続テスト」でトークンを使わずに確認できます）。画面で入れたキーは DB に保存され、`.env` のキーより優先されます。画面には末尾4文字しか出ません。DB のバックアップファイルにもキーが入るので、人に渡さないでください。

`.env` に書く場合は、`backend/.env` を作ってキーを入れ、バックエンドを再起動します（`.env` は Git に入りません）。

```sh
cp backend/.env.example backend/.env   # 使うほうの ANTHROPIC_API_KEY= / GEMINI_API_KEY= にキーを書く
docker compose restart backend
```

`.env` には `ANTHROPIC_API_KEY=sk-ant-...` のように**名前＝キー**の形で書きます（キーだけを書いても読み込まれません）。キーは画面側の `frontend/.env` には絶対に入れないでください（ブラウザに配られます）。AI の待ち時間の上限は60秒（`AI_TIMEOUT_SECONDS`）です。

設定画面では、キーのない会社のモデルは選べません。キーが空のまま動かした場合、開発時はエラーにならずモックAIで答えます（答えに「【モック】」や「（モックAI）」が付きます）。

AI の呼び出しは `backend/app/services/llm/` にまとまっています。機能側（`ai_service.py`）は「プロンプトと JSON スキーマ」を `LlmClient` に渡すだけで、各社の違いはアダプタ（`anthropic_llm.py` / `gemini_llm.py` / `mock_llm.py`）が吸収します。どのアダプタを使うかは `factory.py` がモデル名から決めます。別の会社の AI を足すときは、アダプタを1つ書いて `factory.py` と設定のモデル一覧（`app/schemas/settings.py`）に加えます。

ブラウザ側だけで AI をモックしたいときは `frontend/.env.development` の `VITE_MOCK_AI=true` にします（MSW）。

## Claude Desktop から使う（MCP サーバー）

`mcp/` に、Claude Desktop からアプリを操作する MCP サーバーがあります。話しかけるだけで、次のことができます。

- 単語の登録・修正（会話の英文が例文になる）、単語の解説の作り置き
- 英語日記の添削と保存、IELTS のエッセイの採点
- 英文法・IELTS の講義と確認問題、IELTS の話題別語彙を作る
- 「今日の授業を用意して」：今日のメニューを読んで、足りない講義・問題・語彙を用意する

アプリが動いている Mac の Claude Desktop でだけ使えます（claude.ai のブラウザ版・スマホアプリからは使えません。GCP に移すと使えるようになる予定）。設定方法と頼み方は [mcp/README.md](mcp/README.md) を見てください。

## 開発コマンド

backend（`backend/` で実行）

```sh
uv run pytest -q        # テスト
uv run ruff check .     # lint
uv run mypy app         # 型チェック
uv run alembic upgrade head   # マイグレーション（新しいリビジョンを追加したら）
```

frontend（`frontend/` で実行）

```sh
pnpm test               # テスト
pnpm test:coverage      # カバレッジ（frontend/coverage/ に出力）
pnpm lint
pnpm typecheck
```

mcp（`mcp/` で実行）

```sh
uv run pytest -q
uv run ruff check .
uv run mypy src tests
```

GitHub Actions（`.github/workflows/ci.yml`）で、push のたびに backend・frontend・mcp の lint・型チェック・テストが走ります。

## データ

- データはすべて `backend/dev.db`（SQLite）に入っています。Git には入りません。
- 設定画面の「バックアップをダウンロード」で DB ファイルを丸ごと保存できます。復元は、そのファイルを `backend/dev.db` と差し替えるだけです。
- 設定画面から単語帳を JSON で書き出し・読み込みできます（学習履歴は含みません）。
