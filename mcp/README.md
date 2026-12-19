# english-app-mcp

Claude Desktop と話すだけで英語アプリを操作できるようにする MCP サーバーです。単語の登録、英語日記の添削、英文法・IELTS の講義と確認問題、IELTS の語彙、エッセイの採点、「今日の授業の用意」ができます。講義や添削の中身は Claude Desktop（サブスク）が書くので、アプリの API 料金はかかりません。

Claude Desktop がこのサーバーを（stdio で）起動し、サーバーが Mac 上で動いている英語アプリのバックエンド（`http://localhost:8000` の `/api/...`）を呼びます。道具や説明文を変えたら、Claude Desktop を Cmd+Q で終了して起動し直してください。

## よく使う頼み方

| 頼み方 | すること |
|---|---|
| 「今日の授業を用意して」 | 今日のメニューを読み、足りない講義・確認問題・IELTS 語彙を用意して、今日やることを順に伝える |
| 「英文法の講義を作って」 | 目次の次の講義を書き、確認問題も作る |
| 「今週の振り返りをして」（日曜） | 弱点（確認問題のミス・添削）を見て補習の講義を「あなた専用」の章に足し、今週の弱点と来週の重点を保存する（今日のメニューにチェックが付く） |
| （英語で日記を書いて）「添削して」 | 添削・解説・IELTS の評価・お手本を返し、アプリに保存 |
| 「エッセイを採点して」 | アプリで提出した IELTS のエッセイを採点して保存 |
| 「IELTS の語彙を用意して」 | 話題ごとに語彙と例文を単語帳に登録 |
| 「この単語登録して」 | 会話の英文を例文にして単語帳に登録 |

## できること

| ツール | 内容 |
|---|---|
| `register_word` | 単語・熟語を1つ登録します。日本語の意味・品詞・CEFR レベルに加えて、**会話の中でその単語が出てきた英文と和訳**を一緒に保存し、アプリではそれが例文として表示されます |
| `register_words` | 複数の単語をまとめて登録します。1語ずつ結果を返し、途中で失敗した単語があっても残りは登録します |
| `search_words` | 単語帳にすでにある単語を探します（英語の見出し語・日本語の意味の部分一致）。意味・CEFR・学習状態を返します |
| `list_unexplained_words` | 学習テストで出す「単語の解説」がまだない単語を、意味・例文・紛らわしい語と一緒に返します |
| `save_explanations` | Claude が書いた単語の解説をまとめて保存します。保存済みの単語は、テストでアプリの AI（API 課金）を呼びません |

- 登録済みの単語は重複しません。違う意味なら意味が追加され、新しい英文なら例文が追加されます（CEFR はすでに判定済みならそのまま）。
- 結果は「新規登録しました」「既存の単語に意味と例文を追加しました」「既に登録済みです」のどれかと、意味・CEFR・学習状態（未学習／覚えていない／覚えかけ／覚えた）・id で返ります。
- Claude からの登録は、例文の出どころが `mcp` として保存されます。
- Claude には「ユーザーが頼んだときだけ登録する」「辞書形で登録する（tired などの分詞形容詞はそのまま）」「2語以上の表現や句動詞は熟語にする」「a / the / I / be のような基本語は頼まれない限り登録しない」と指示してあります。

## 英語日記

Claude Desktop に英語で日記を書いて「添削して」と頼むと、会話で添削・解説・IELTS の評価・お手本を返したうえで、アプリに保存します。

| ツール | 内容 |
|---|---|
| `save_diary` | 日記・添削・直した箇所と解説・お手本（AIが書くなら）とそれが添削版より良い理由・IELTS Writing の4観点のバンド・総評・単語を保存。単語は単語帳に自動で登録され、日記の文が例文になります |
| `list_diaries` / `show_diary` | 過去の日記を見る（「先週の日記と比べてどう？」など） |
| `update_diary` | 日記の一部を直す（例：前に保存した日記に「添削版との違い」を足す） |
| `delete_diary` | 日記を削除（はっきり頼んだときだけ。単語帳の単語は残ります） |

アプリでは ホーム →「英語日記」で、点数 → 日記 → 添削 → AIが書くなら → 単語 の順に見られます。

## 単語の解説を作り置きする（API 課金なし）

学習テストで答えた後に出る「AIの解説」は、まだない単語だとその場でアプリの API キーで作ります（初回だけ課金）。
Claude Desktop に頼めば、サブスクの範囲で先に作って保存できます。

- 「単語の解説を10語ずつ作って保存して」→ `list_unexplained_words` で取って、書いて、`save_explanations` で保存。残りの語数を返します
- 1回の会話で何十語も続けると、Claude Desktop の利用上限や会話の長さに当たります。区切りのいいところで新しい会話にして「続きをやって」と頼んでください（保存済みの単語は出てこないので、続きから始まります）

## 間違えて登録したものを直す・消す

- 「grab の意味が違ってた、見せて」→ `show_word` が意味と例文を番号付き（意味#12、例文#3）で表示
- 「意味#12 を『つかむ』に直して」→ `update_meaning`／「その意味は消して」→ `delete_meaning`
- 「grabb じゃなくて grab だった」→ `update_word`（見出し語・種類・CEFR）
- 「その例文の和訳が違う、直して」→ `update_example`（英文・和訳をその場で修正）／「その例文は違う、消して」→ `delete_example`
- 「その単語ごと消して」→ `delete_word`（あなたがはっきり頼んだときだけ使うよう、Claude に伝えてあります。学習の記録も消え、元に戻せません）

## 使えるところ（制限）

- **アプリが動いている Mac の Claude Desktop だけ**で使えます。Claude Desktop がこの Mac 上でサーバーを起動し、`localhost` のアプリにつなぐためです。
- claude.ai（ブラウザ版）やスマホの Claude アプリからは使えません。
- 英単語アプリ（Docker）が起動していないと、「英単語アプリのサーバーに接続できません。Docker でアプリが起動しているか確認してください」と返ります。

## セットアップ

1. 英単語アプリを起動しておきます（リポジトリのルートで `docker compose up`）。
2. `uv` の場所を確認します。Claude Desktop はターミナルの PATH を引き継がないので、**絶対パス**で指定します。

   ```sh
   which uv    # 例: /Users/administrator/.local/bin/uv
   ```

3. Claude Desktop の設定ファイルを開きます。Claude Desktop の「設定 → 開発者 → 構成を編集（Edit Config）」から開けます。ファイルは `~/Library/Application Support/Claude/claude_desktop_config.json` です（なければ作ります）。
4. `mcpServers` に次を追加します（すでに他のサーバーがあれば、その中に `"english-app": {...}` を足します）。

   ```json
   {
     "mcpServers": {
       "english-app": {
         "command": "/Users/administrator/.local/bin/uv",
         "args": [
           "--directory",
           "/Users/administrator/Projects/english_app/mcp",
           "run",
           "english-app-mcp"
         ],
         "env": {
           "ENGLISH_APP_API_URL": "http://localhost:8000"
         }
       }
     }
   }
   ```

   - `command` は手順 2 で調べた `uv` のパスにします。
   - `ENGLISH_APP_API_URL` はバックエンドの URL です（省略時は `http://localhost:8000`）。
   - 初回起動時に `uv` が依存パッケージを自動で入れます。

5. **Claude Desktop を完全に終了して起動し直します**（ウィンドウを閉じるだけでは不十分です。メニューの「Claude → Claude を終了」か ⌘Q）。
6. 新しいチャットの入力欄にあるツールのメニューに `english-app`（3つのツール）が出ていれば準備完了です。初めてツールを使うときは、Claude Desktop が実行の許可を求めてきます。

うまく動かないときは、Claude Desktop のログ `~/Library/Logs/Claude/mcp-server-english-app.log` を見てください。

## 話しかけ方の例

- 「今の文の *exhausted* を単語帳に登録して」
- 「この単語登録して」（直前に話題にした単語を登録します）
- 「さっきの文に出てきた知らない単語をまとめて登録して」
- 「*give up on* って登録してあったっけ？」
- 「この会話で出てきた B2 以上の単語を登録しておいて」
- 「単語帳に『疲れ』って意味の単語、何がある？」

## 開発

`mcp/` で実行します（バックエンドとは別の uv プロジェクトです）。

```sh
uv run pytest -q          # テスト（httpx.MockTransport を使い、実際のサーバーには接続しません）
uv run ruff check .       # lint
uv run ruff format .      # 整形
uv run mypy src tests     # 型チェック
```

構成:

- `src/english_app_mcp/client.py` — バックエンドの `/api/vocab` を呼ぶクライアント。接続できないときやエラーのときは日本語のメッセージにします
- `src/english_app_mcp/tools.py` — 各ツールの処理と、Claude に返す日本語の要約
- `src/english_app_mcp/server.py` — MCP サーバー本体（ツールの名前・説明・引数）。`english-app-mcp` コマンドの入口
- `tests/fake_backend.py` — テスト用の、メモリ上で動く `/api/vocab` の代役

動作確認には [MCP Inspector](https://github.com/modelcontextprotocol/inspector) も使えます。

```sh
npx @modelcontextprotocol/inspector uv --directory "$PWD" run english-app-mcp
```

## IELTS（General Training）

講義とお題は Claude Desktop が作り、エッセイはアプリで書いて提出、採点は Claude Desktop が行います（API 料金なし）。

| ツール | 使い方 |
|---|---|
| `add_writing_prompts` / `list_writing_prompts` | 「Task 2 のお題を5つ作って」。本番と同じ形の英語の問題文 |
| `list_essays` / `show_essay` / `grade_essay` | 「エッセイを採点して」。日記と同じく4観点・添削・お手本と良い理由・単語（単語帳に自動登録） |

アプリでは ホーム →「IELTS」→「Writing Task 2」で、講義 → 練習（40分タイマー・語数カウント・下書きの自動保存）→ 書いたエッセイ の順に並びます。

## 講義（英文法・IELTS）

講義は目次の「枠」を順に埋める形です。目次は先に決まっていて（英文法は A2〜C1 の78講義、IELTS はパートごと）、Claude Desktop が本文を書きます。

| ツール | 使い方 |
|---|---|
| `show_syllabus` | 目次を #番号・状態（未作成／作成済み／既読）つきで見る |
| `next_lessons_to_write` / `write_lesson` | 「英文法の講義を作って」。次の空き枠を取り、本文（Markdown）を書く |
| `show_lesson` | 講義の本文と補足・Q&A を見る |
| `add_lesson_note` | 講義を読んで質問したことと答えを、講義の「補足・Q&A」に残す |
| `add_lesson` | 弱点に合わせた補習を「あなた専用」の章に足す（ほかの章はユーザーが頼んだときだけ） |
| `update_lesson` / `move_lesson` / `delete_lesson` | 目次の枠を直す・並べ替える・消す（ユーザーが頼んだときだけ） |
| `add_exercises` / `show_exercises` / `update_exercise` / `delete_exercise` | 講義の確認問題（選択・穴埋め・誤文訂正・並べ替え・書き換え）を作る・見る・直す。講義を書いたら続けて作る |
| `show_weak_points` | 間違いの多い講義（確認問題のミス＋添削の講義番号）。「今週の振り返りをして」で使う |

日記の添削（`save_diary`）とエッセイの採点（`grade_essay`）では、文法の直しに当たる講義の番号（`lesson_id`）を付けます。アプリでは直しの下に講義へのリンクが出て、弱点を講義ごとに数えられます。

## 今日の授業

| ツール | 使い方 |
|---|---|
| `show_today_menu` | 「今日の授業を用意して」。アプリの今日のメニューを読み、足りない講義・確認問題・語彙を用意してから、今日やることを順に伝える |
| `show_ielts_topics` / `add_topic_words` | IELTS の12の話題と、その語彙。「IELTS の語彙を用意して」で話題ごとに10〜20語（例文つき）を登録 |
