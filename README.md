# english_app

自分がふだん使う日本語を英語にして、出てきた単語を自動で単語帳にためていく個人用の英語学習アプリです。

- **翻訳**：日本語（または英語）を入れると、AIがニュアンスや丁寧さの違う英語表現をいくつか提案し、そのまま保存します
- **AIと話す**：Claude アプリのように会話しながら英語の言い方を考え、「登録して」と頼むと AI が単語の登録候補カードを出します。登録すると会話の英文が単語の例文になります
- **単語帳**：保存した英文の単語・熟語を自動で抜き出し、CEFRレベルやシーン（タグ）ごとにタイルで表示します。ボード（未学習／覚えていない／覚えかけ／覚えた）でドラッグして学習状況を変えたり、検索欄ですぐ絞り込めます
- **学習**：間隔反復（SM-2ベース）で、4択・入力・フラッシュカード・穴埋め・聞き取り・発話のクイズを出します。問題数・制限時間・1日の目標は学習ページで変えられます
- **統計**：連続学習日数、正答率、カレンダー、今後の復習予定
- **設定**：AI のモデルと API キー、シーンの管理、バックアップ

## ドキュメント

- **コードの地図**（どこに何があるか・どこを変えればいいか・読む順番）：[docs/architecture.md](docs/architecture.md)
- **開発の経緯**（いつ何を作ったか・次にやること）：[docs/history.md](docs/history.md)
- 設計書（なぜそう決めたか）：[docs/design.html](docs/design.html)
- 案内：[docs/README.md](docs/README.md)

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

## Claude Desktop から単語を登録する（MCP サーバー）

`mcp/` に、Claude Desktop と話しながら「この単語登録して」と言うだけで単語帳に登録できる MCP サーバーがあります。会話に出てきた英文が、そのまま単語の例文として保存されます。登録済みの単語を探すこともできます。

アプリが動いている Mac の Claude Desktop でだけ使えます（claude.ai のブラウザ版・スマホアプリからは使えません）。設定方法と話しかけ方の例は [mcp/README.md](mcp/README.md) を見てください。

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
