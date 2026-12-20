"""MCP server (stdio) that lets Claude Desktop add words to the english_app word book."""

import logging
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Annotated, Literal

import httpx
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import Field

from english_app_mcp import curriculum_tools, ielts_tools, today_tools, tools
from english_app_mcp.client import VocabApi, api_base_url
from english_app_mcp.ielts_tools import (
    EssayFeedbackInput,
    PromptInput,
    WritingPart,
)
from english_app_mcp.tools import (
    Cefr,
    DiaryInput,
    DiaryUpdateInput,
    ExplanationInput,
    WordInput,
)

ApiFactory = Callable[[], AbstractAsyncContextManager[VocabApi]]

REQUEST_TIMEOUT_SECONDS = 15.0

INSTRUCTIONS = """\
ユーザーの英単語アプリ（個人用の単語帳）に、会話中に出てきた英単語・熟語を登録するためのツールです。
登録は、ユーザーが頼んだとき（「この単語登録して」など）か、提案に同意したときだけ行ってください。
登録済みか確かめたいときは search_words を使います。
間違えて登録したものは show_word で番号を確かめてから、update_word・update_meaning・
update_example・delete_meaning・delete_example で直します。単語ごと消す delete_word は、ユーザーが
はっきり「削除して」と言ったときだけ使います。
「単語の解説を作って」と頼まれたら、list_unexplained_words で解説がまだない単語を取り、
1語ずつ解説を書いて save_explanations で保存します（アプリの学習テストで表示されます）。
英語の日記を見せられて添削を頼まれたら、会話で添削・解説・IELTS の評価・お手本を伝えたうえで、
save_diary で保存します（保存しないでと言われたときを除く）。\
過去の日記は list_diaries・show_diary で見られます。
英文法と IELTS の講義は、目次（show_syllabus）の枠を順に埋めます。「講義を作って」と言われたら \
next_lessons_to_write で次の空き枠を取り、write_lesson で本文を書きます。目次の講義を足したり \
並べ替えたりするのはユーザーが頼んだときだけで、\
弱点に合わせた補習は「あなた専用」の章に add_lesson で足します。\
講義を読んだユーザーの質問に答えたら、add_lesson_note で講義に残します。
講義を書いたら、続けてその講義の確認問題を add_exercises で作ります（本文だけで終えない）。\
「今週の振り返りをして」と言われたら、save_weekly_review の説明の手順で振り返り、最後に保存します。
「今日の授業を用意して」と言われたら、PREPARE の手順（show_today_menu の説明）で用意します。
IELTS の練習のお題は add_writing_prompts で保存します。\
ユーザーはアプリでお題を選んで書き、提出します。「エッセイを採点して」と言われたら \
list_essays で採点待ちを確かめ、show_essay で読み、grade_essay で採点を保存します。"""

REGISTER_RULES = """\
- ユーザーが頼んだとき（「この単語登録して」「今の単語、単語帳に入れて」など）か、\
あなたの提案にユーザーが同意したときだけ登録してください。勝手に登録しないこと。
- headword は辞書形にする（went→go, dogs→dog）。ただし tired・interested・broken のような\
分詞形容詞は形容詞としてそのまま登録する。
- 固有名詞・略語は大文字を残す（Rhodes Scholar, ATAR, Dean's List）。それ以外は小文字で書く。
- 2語以上の熟語・句動詞・決まり文句（give up, look forward to, by the way など）は\
kind を "idiom" にする。
- a, the, I, be, and のような基本的な機能語は、ユーザーが明示的に頼まない限り登録しない。
- meaning_ja はこの会話での意味、cefr は A1〜C2 の見立て。
- part_of_speech は次のどれか1つで、その語に実際にある品詞を選ぶ: \
名詞, 動詞, 形容詞, 副詞, 代名詞, 前置詞, 接続詞, 助動詞, 冠詞, 限定詞, 数詞, 間投詞, 句動詞, 熟語
- example_sentence には、この会話でその単語が実際に出てきた英文をそのまま入れ、\
example_translation にその自然な日本語訳を入れる。\
アプリではこの文が単語の例文として表示されるので、作った文より会話中の実際の文を優先すること。
- すでに登録済みの単語は重複せず、違う意味や新しい例文だけが追加されます。"""

REGISTER_WORD_DESCRIPTION = f"""\
英単語・熟語を1つ、ユーザーの英単語アプリの単語帳に登録します。

{REGISTER_RULES}

結果として「新規登録」か「既存の単語に意味/例文を追加」か、意味・CEFR・学習状態・id を返します。\
結果はユーザーに短く伝えてください。"""

REGISTER_WORDS_DESCRIPTION = f"""\
複数の英単語・熟語をまとめて単語帳に登録します（各要素は register_word と同じ項目）。\
1つが失敗しても残りは登録し、1語につき1行で結果を返します。

{REGISTER_RULES}"""

SEARCH_WORDS_DESCRIPTION = """\
ユーザーの単語帳にすでに登録されている単語・熟語を探します。英語の見出し語か日本語の意味の\
一部で検索でき（部分一致）、\
見出し語・意味・CEFR・学習状態（未学習/覚えていない/覚えかけ/覚えた）を返します。\
「それはもう登録済みです」と伝えたり、登録前に重複を確かめたりするときに使います。"""


LIST_UNEXPLAINED_DESCRIPTION = """\
学習テストで表示する「単語の解説」がまだない単語を、解説を書くのに必要な情報（意味・CEFR・\
テストで空欄にする例文・選択肢に出る紛らわしい語）と一緒に返します。残りの語数もわかります。\
ユーザーに「単語の解説を作って」と頼まれたときに使い、続けて save_explanations で保存します。"""

SAVE_EXPLANATIONS_DESCRIPTION = """\
list_unexplained_words で取った単語の解説を、まとめて単語帳に保存します（1回に10語程度まで）。\
保存した解説は学習テストで答えた後に表示され、アプリは AI（API）を呼ばずにそれを使います。
書き方（あなたは日本人の大人の英語学習者を教える、経験豊富な英語教師です。\
テストで迷わないための解説を書く）:
- すべて日本語で、簡潔に。英語の語句や例はそのまま英語で書いてよい
- point: この語の要点を1〜2文で（コアイメージ・覚え方）
- usage: 品詞・語法・よく一緒に使う語。例文があれば、その文の中でこの語がどういう働きをしているか\
（入るのは副詞でなく形容詞、後ろは動名詞、など）
- look_alikes: 渡された紛らわしい語それぞれについて、意味と見分け方\
（品詞・綴り・使う場面）。なければ空
- related: 似た語・別の言い方・反対の意味の語（2〜4個）と、この語との違い
- 辞書にない意味や用法を作らない
保存後、残りの語数を返します。続けるかはユーザーの指示に従ってください。"""


SAVE_DIARY_DESCRIPTION = """\
ユーザーの英語日記を、添削・評価・お手本・単語と一緒にアプリに保存します。\
アプリの日記ページで「日記 → 添削 → AIが書くなら → 単語」の順に表示され、\
words の語は単語帳に自動で登録されます。
手順: ユーザーが日記を書いたら、会話の中で添削結果・解説・バンドを伝え、\
その内容をこのツールで保存します。\
同じ日記を二重に保存しないこと（直すときは update_diary）。
- original_text: ユーザーが書いた英文をそのまま。\
corrected_text: 学習者の文と言いたいことを活かした最小限の添削
- corrections: 直した箇所ごとに、元の部分・直した部分・種類・日本語の解説（なぜそうなるか、\
品詞や時制などの考え方）。文法の直しには、当たる英文法の講義の lesson_id を付ける\
（show_syllabus grammar で一度確かめる）
- model_text: 同じ内容をネイティブが自然に書くならこう、\
というお手本（レベルは学習者より少し上）と、その和訳
- model_notes: 添削版も間違いではないのに、なぜお手本の方が良いのかを2〜5個。\
添削版の該当部分（corrected、新しく足した内容なら空）・お手本の該当部分（model）・\
理由（explanation: 自然さ、情報量、文のつながり、語彙の幅、言い回しのニュアンスなど）
- scores: IELTS Writing の4観点を 0〜9 の整数で、理由を日本語で1〜2文。日記なので Task Response は\
「伝えたい出来事や気持ちが十分・明確に書けているか」で見る。甘くつけず、IELTS の公開基準に合わせる\
（目安: 5=意図は伝わるが誤りが多く語彙が限られる / 6=誤りはあるが意味は明確、ある程度の幅 / \
7=複雑な文もこなし誤りは時々 / 8=ほぼ誤りがなく自然）。Overall はアプリが平均から計算する
- comment: 総評（良かった点と、次に気をつける1〜2点）
- words: 単語帳に登録する語。used は日記でユーザーが使った語・熟語のうち覚える価値のあるもの\
（a, the, I, go, very のような基本語は除く）、suggested は添削やお手本で出てきた、\
覚えてほしい語・表現。\
headword は辞書形、例文は used なら添削後の日記の文、suggested ならお手本の文を、\
和訳と一緒に入れる"""

UPDATE_DIARY_DESCRIPTION = """\
保存済みの日記を直します（show_diary で中身を確かめてから）。変えたい項目だけ指定します。\
corrections・model_notes・words を指定すると、\
その一覧がまるごと置き換わります（words の語は単語帳に登録されます）。"""


ADD_PROMPTS_DESCRIPTION = """\
IELTS Writing の練習用のお題をアプリに追加します（まとめて複数可）。\
ユーザーはアプリでお題を選び、時間を計って書いて提出します。
Task 2（General Training）: 仕事・家族・暮らし・教育・技術・環境など身近な話題で、\
本番と同じ英語の問題文にします。型（essay_type）ごとの決まった問いかけを使います:
- opinion: "To what extent do you agree or disagree?"
- discussion: "Discuss both views and give your own opinion."
- advantages: "Do the advantages outweigh the disadvantages?"
- problem_solution: "What are the causes of this problem and what solutions can you suggest?"
- two_part: 2つの直接の質問
最後に "Write at least 250 words." を付けます。\
既存のお題（list_writing_prompts）と話題が重ならないようにし、型が偏らないようにします。"""

GRADE_ESSAY_DESCRIPTION = """\
アプリで提出された IELTS Writing のエッセイを採点して保存します（先に show_essay で読む）。\
アプリのエッセイページに、日記と同じく「点数 → 書いた英文 → 添削 → お手本と良い理由 → 単語」で\
表示され、words の語は単語帳に自動で登録されます。もう一度採点すると上書きされます。
採点は IELTS General Training Writing Task 2 の公開バンド基準に合わせ、甘くつけません。\
各観点 0〜9 の整数、理由は日本語で1〜2文:
- task_response（Task Response）: 問いのすべての部分に答えているか、立場が最後まで明確か、\
主張が具体例や理由で展開・裏付けられているか。250語未満は減点し、話題からずれた内容も減点
- coherence_cohesion: 段落分け、論理の流れ、つなぎ言葉の適切さ（使いすぎ・機械的な使用も減点）、\
指示語
- lexical_resource: 語彙の幅と正確さ、コロケーション、言い換え、綴り
- grammatical_range_accuracy: 複文などの文の幅、誤りの頻度、誤りが意味の妨げになるか
目安: 5=立場や展開が不十分で誤りが目立つ / 6=問いに答え意味は明確だが展開や正確さにむらがある / \
7=立場が明確で展開も十分、誤りは時々 / 8=ほぼ誤りがなく、主張の展開が的確
- corrected_text: 書き手の構成と主張を活かした最小限の添削。\
corrections: 直した箇所ごとに元の部分・直した部分・種類・日本語の解説。\
文法の直しには当たる英文法の講義の lesson_id（show_syllabus grammar の #番号）を付ける
- model_text: 同じお題で、書き手より1バンドほど上のお手本（250〜300語）と和訳。\
model_notes: 添削版も正しいのに、なぜお手本の方が良いのか2〜5個（構成・展開・語彙・つなぎ方）
- comment: 良かった点と、次のバンドに上がるために直すべき1〜3点
- words: used はエッセイで使った覚える価値のある語、suggested は添削・お手本の\
IELTS で役立つ語・表現。例文は添削後の文かお手本の文を和訳と一緒に"""


WRITE_LESSON_DESCRIPTION = """\
目次の講義の枠に本文を書きます（next_lessons_to_write や show_syllabus の #番号）。\
すでに本文があれば書き直しになります（先に show_lesson で読む）。
本文は日本語の Markdown。枠のタイトルと目的（goal）の範囲だけを扱い、\
前後の講義の内容は「第N章で扱います」と触れるだけにします。
英文法の講義の順番:
1. ひとことで（この文法の核心を1〜2文）
2. 形と意味（表や箇条書き）
3. 使い方と例文（英文＋和訳を5〜8個、日常と IELTS ライティング寄りの両方）
4. 日本人が間違えやすい点（誤文 → 正しい文）
5. IELTS ライティングでの使い方（バンドを上げる使い方、使いすぎの注意）
6. まとめ（3行）
IELTS のパートの講義は、何を問われるか・採点基準・解き方の手順・よくある失敗・\
使える表現・お手本の順。
ユーザーの日記（list_diaries・show_diary）や採点済みエッセイ（list_essays）があれば、\
この講義に当たる実際の間違いを例に使います。"""

ADD_EXERCISES_DESCRIPTION = """\
講義の確認問題をアプリに保存します（講義を書いたら続けて作る。\
先に show_exercises で重複を確認）。\
ユーザーは講義を読んだあとアプリで解き、答えはアプリが自動で採点します。間違えた問題は翌日、\
正解した問題は間隔を空けて、また出題されます。
- 1講義に6〜10問。形式を混ぜる（choice・fill を中心に、correct・reorder・transform も必ず入れる）
- 講義で扱った範囲だけを問い、易しいものから難しいものへ並べる
- answers には正解として認めるものを全部入れる（短縮形 it's / it is、言い方の違う書き換えなど）。\
採点は大文字小文字・空白・文末のピリオドを区別しない
- choice の選択肢は、日本人が実際に迷うもの（時制・品詞・単数複数など）にする
- reorder の choices は正しい順の語句で、アプリが混ぜて出す。prompt はその日本語訳
- explanation は「なぜその答えか」を日本語で1〜2文
- ユーザーの日記・エッセイで実際に間違えた文（show_diary・show_essay）があれば、\
correct の問題にして origin に出どころ（例: 12/18 の日記より）を書く"""

SHOW_TODAY_DESCRIPTION = """\
アプリの今日のメニュー（今日やることの順番と、終わったかどうか）を返します。\
「今日の授業を用意して」「今日の勉強は？」と言われたら、まずこれを使います。
PREPARE の手順:
1. show_today_menu で今日の項目を見る。「用意が必要」と出た項目を用意する
2. 英文法・IELTS の講義が未作成なら、その講義#に write_lesson で本文を書き、\
add_exercises で確認問題も作る（本文だけで終えない）。\
書く前に show_weak_points と最近の日記（list_diaries・show_diary）を見て、\
ユーザーの実際の間違いを例や確認問題（origin つき）に使う
3. IELTS 語彙の用意が必要なら、show_ielts_topics で語の少ない話題を選び、\
add_topic_words で10〜20語入れる
3b. Writing Task 2 の「お題を5つ作って」が出ていたら、\
add_writing_prompts でまだ書いていないお題を足す\
（毎日1本書くので、5つ程度は常に残す）
4. ユーザーが「今日は○○を重点的に」と言ったら、それに合わせる\
（目次にない補習なら「あなた専用」の章に add_lesson して書く）
5. 最後に、今日のメニューを上から順に、何をどこでやるかを短く伝える\
（用意したもの・アプリで開く場所・目安の時間）"""

SAVE_REVIEW_DESCRIPTION = """\
週に1回（日曜）の振り返りを保存します。保存するとアプリの今日のメニューの「今週の振り返り」に\
チェックが付き、同じ週にもう一度保存すると上書きされます。日曜にできなかった分は、翌週の月〜土に\
保存すると先週の分になります。
振り返りの手順（「今週の振り返りをして」と言われたら）:
1. show_weekly_reviews で先週決めた重点を確かめる
2. show_weak_points（確認問題のミス・添削の講義番号）、list_diaries・show_diary、list_essays で\
今週の間違いの傾向を見る
3. 弱い文法には「あなた専用」の章に補習の講義を add_lesson して書き\
（write_lesson・add_exercises）、\
必要なら IELTS 語彙も足す
4. ユーザーに、今週の良かった点・弱点・来週の重点を短く伝え、意見を聞いて調整する
5. summary（今週の弱点と、足した補習など、Markdown）と focus（来週の重点を1〜2行）を保存する"""

ADD_TOPIC_WORDS_DESCRIPTION = """\
IELTS の話題（show_ielts_topics の #番号）に語彙を登録します。単語帳に入り、その話題の\
学習テストで出題されます。すでにある語は重複せず、新しい例文だけ足されます。
- 1回に10〜20語。CEFR B1〜C1（B2中心）で、その話題の IELTS ライティング・スピーキングで\
実際に使える語。a / the / go のような基本語や A1〜A2 の語は入れない
- 単語だけでなく、よく使うコロケーション・言い回し（kind=idiom。例: tackle climate change）も入れる
- headword は辞書形、meaning_ja はこの話題での意味、part_of_speech と cefr も付ける
- example_sentence は IELTS のエッセイで使える自然な1文（15〜25語）、example_translation は和訳
- 先に show_ielts_topics（topic_id 指定）でその話題の登録済みの語を見て、重ならないようにする"""

ADD_LESSON_DESCRIPTION = """\
章に講義の枠を足します（本文はあとで write_lesson）。\
弱点に合わせた補習は「あなた専用」の章（show_syllabus の章#）に足します。\
それ以外の章（英文法の目次や IELTS のパート）に足すのは、ユーザーが頼んだときだけです。\
同じ内容の講義がないか、先に show_syllabus で確かめてください。"""


def _desc(field: str) -> str | None:
    return WordInput.model_fields[field].description


@asynccontextmanager
async def backend_api() -> AsyncIterator[VocabApi]:
    async with httpx.AsyncClient(base_url=api_base_url(), timeout=REQUEST_TIMEOUT_SECONDS) as http:
        yield VocabApi(http)


def build_server(make_api: ApiFactory = backend_api) -> MCPServer:
    server = MCPServer(name="english-app", instructions=INSTRUCTIONS)
    writes = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True)

    @server.tool(title="単語帳に登録", description=REGISTER_WORD_DESCRIPTION, annotations=writes)
    async def register_word(
        headword: Annotated[str, Field(min_length=1, description=_desc("headword"))],
        meaning_ja: Annotated[str, Field(min_length=1, description=_desc("meaning_ja"))],
        kind: Annotated[Literal["word", "idiom"], Field(description=_desc("kind"))] = "word",
        part_of_speech: Annotated[str | None, Field(description=_desc("part_of_speech"))] = None,
        cefr: Annotated[Cefr | None, Field(description=_desc("cefr"))] = None,
        example_sentence: Annotated[
            str | None, Field(description=_desc("example_sentence"))
        ] = None,
        example_translation: Annotated[
            str | None, Field(description=_desc("example_translation"))
        ] = None,
    ) -> str:
        word = WordInput(
            headword=headword,
            meaning_ja=meaning_ja,
            kind=kind,
            part_of_speech=part_of_speech,
            cefr=cefr,
            example_sentence=example_sentence,
            example_translation=example_translation,
        )
        async with make_api() as api:
            return await tools.register_word(api, word)

    @server.tool(
        title="単語帳にまとめて登録", description=REGISTER_WORDS_DESCRIPTION, annotations=writes
    )
    async def register_words(
        words: Annotated[list[WordInput], Field(min_length=1, description="登録する単語のリスト")],
    ) -> str:
        async with make_api() as api:
            return await tools.register_words(api, words)

    @server.tool(
        title="単語帳を検索",
        description=SEARCH_WORDS_DESCRIPTION,
        annotations=ToolAnnotations(read_only_hint=True),
    )
    async def search_words(
        query: Annotated[
            str,
            Field(min_length=1, max_length=200, description="英語の見出し語か日本語の意味の一部"),
        ],
    ) -> str:
        async with make_api() as api:
            return await tools.search_words(api, query)

    edits = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True)
    removes = ToolAnnotations(read_only_hint=False, destructive_hint=True, idempotent_hint=True)
    VocabId = Annotated[
        int, Field(description="単語の id（register_word・search_words の結果に出る）")
    ]

    @server.tool(
        title="単語の詳細",
        description=(
            "単語帳の単語1つの詳細を表示します。意味と例文に番号（意味#1、例文#2 など）が付くので、"
            "直したり消したりする前に必ずこれで番号を確かめてください。"
        ),
        annotations=ToolAnnotations(read_only_hint=True),
    )
    async def show_word(vocab_id: VocabId) -> str:
        async with make_api() as api:
            return await tools.show_word(api, vocab_id)

    @server.tool(
        title="単語を直す",
        description=(
            "間違えて登録した単語の見出し語のつづり・種類（word/idiom）・CEFR を直します。"
            "変えたい項目だけ指定します。直した先と同じ単語がもうある場合は直せないので、"
            "そのときはユーザーに伝えて、どちらかを消すか相談してください。"
        ),
        annotations=edits,
    )
    async def update_word(
        vocab_id: VocabId,
        headword: Annotated[str | None, Field(description="正しい見出し語（辞書形）")] = None,
        kind: Annotated[
            Literal["word", "idiom"] | None, Field(description="1語なら word、熟語なら idiom")
        ] = None,
        cefr: Annotated[Cefr | None, Field(description="正しい CEFR レベル")] = None,
    ) -> str:
        async with make_api() as api:
            return await tools.update_word(api, vocab_id, headword=headword, kind=kind, cefr=cefr)

    @server.tool(
        title="意味を直す",
        description="単語の意味の1つ（show_word の 意味#番号）の日本語訳や品詞を直します。",
        annotations=edits,
    )
    async def update_meaning(
        vocab_id: VocabId,
        meaning_id: Annotated[int, Field(description="show_word で見た 意味#番号 の番号")],
        meaning_ja: Annotated[str | None, Field(description="正しい日本語の意味")] = None,
        part_of_speech: Annotated[str | None, Field(description=_desc("part_of_speech"))] = None,
    ) -> str:
        async with make_api() as api:
            return await tools.update_meaning(
                api, vocab_id, meaning_id, meaning_ja=meaning_ja, part_of_speech=part_of_speech
            )

    @server.tool(
        title="意味を消す",
        description=(
            "間違った意味を1つ消します（show_word の 意味#番号）。最後の1つは消せないので、"
            "そのときは update_meaning で書き換えてください。"
        ),
        annotations=removes,
    )
    async def delete_meaning(
        vocab_id: VocabId,
        meaning_id: Annotated[int, Field(description="show_word で見た 意味#番号 の番号")],
    ) -> str:
        async with make_api() as api:
            return await tools.delete_meaning(api, vocab_id, meaning_id)

    @server.tool(
        title="例文を直す",
        description=(
            "例文（show_word の 例文#番号）の英文や和訳をその場で直します。"
            "消して登録し直す必要はありません。変えたい項目だけ指定します。"
        ),
        annotations=edits,
    )
    async def update_example(
        vocab_id: VocabId,
        example_id: Annotated[int, Field(description="show_word で見た 例文#番号 の番号")],
        english_sentence: Annotated[str | None, Field(description="正しい英文")] = None,
        japanese_translation: Annotated[str | None, Field(description="正しい和訳")] = None,
    ) -> str:
        async with make_api() as api:
            return await tools.update_example(
                api,
                vocab_id,
                example_id,
                english_sentence=english_sentence,
                japanese_translation=japanese_translation,
            )

    @server.tool(
        title="例文を消す",
        description="間違って付いた例文を1つ消します（show_word の 例文#番号）。",
        annotations=removes,
    )
    async def delete_example(
        vocab_id: VocabId,
        example_id: Annotated[int, Field(description="show_word で見た 例文#番号 の番号")],
    ) -> str:
        async with make_api() as api:
            return await tools.delete_example(api, vocab_id, example_id)

    @server.tool(
        title="単語を削除",
        description=(
            "単語を単語帳から削除します。意味・例文・学習の記録もすべて消え、元に戻せません。"
            "ユーザーがその単語の削除をはっきり頼んだときだけ使い、迷ったら先に確認してください。"
        ),
        annotations=removes,
    )
    async def delete_word(vocab_id: VocabId) -> str:
        async with make_api() as api:
            return await tools.delete_word(api, vocab_id)

    @server.tool(
        title="解説がまだない単語",
        description=LIST_UNEXPLAINED_DESCRIPTION,
        annotations=ToolAnnotations(read_only_hint=True),
    )
    async def list_unexplained_words(
        limit: Annotated[int, Field(ge=1, le=50, description="取得する語数")] = 10,
    ) -> str:
        async with make_api() as api:
            return await tools.list_unexplained_words(api, limit)

    @server.tool(
        title="単語の解説を保存", description=SAVE_EXPLANATIONS_DESCRIPTION, annotations=edits
    )
    async def save_explanations(
        explanations: Annotated[
            list[ExplanationInput], Field(min_length=1, description="保存する解説のリスト")
        ],
    ) -> str:
        async with make_api() as api:
            return await tools.save_explanations(api, explanations)

    DiaryId = Annotated[int, Field(description="日記の番号（list_diaries の #番号）")]

    @server.tool(title="日記を保存", description=SAVE_DIARY_DESCRIPTION, annotations=writes)
    async def save_diary(diary: DiaryInput) -> str:
        async with make_api() as api:
            return await tools.save_diary(api, diary)

    @server.tool(
        title="日記の一覧",
        description=(
            "保存した英語日記の一覧（新しい順）を、日付・Overall バンド・書き出しと一緒に返します。"
            "上達の振り返りや、前の日記と比べるときに使います。"
        ),
        annotations=ToolAnnotations(read_only_hint=True),
    )
    async def list_diaries() -> str:
        async with make_api() as api:
            return await tools.list_diaries(api)

    @server.tool(
        title="日記を見る",
        description="保存した日記1つの全文・添削・お手本・バンド・単語を表示します。",
        annotations=ToolAnnotations(read_only_hint=True),
    )
    async def show_diary(diary_id: DiaryId) -> str:
        async with make_api() as api:
            return await tools.show_diary(api, diary_id)

    @server.tool(title="日記を直す", description=UPDATE_DIARY_DESCRIPTION, annotations=edits)
    async def update_diary(diary_id: DiaryId, changes: DiaryUpdateInput) -> str:
        async with make_api() as api:
            return await tools.update_diary(api, diary_id, changes)

    @server.tool(
        title="日記を削除",
        description=(
            "日記を削除します（単語帳に登録した単語は残ります）。元に戻せないので、"
            "ユーザーがはっきり頼んだときだけ使ってください。"
        ),
        annotations=removes,
    )
    async def delete_diary(diary_id: DiaryId) -> str:
        async with make_api() as api:
            return await tools.delete_diary(api, diary_id)

    CourseArg = Annotated[curriculum_tools.Course, Field(description="grammar（英文法）か ielts")]
    LessonId = Annotated[int, Field(description="講義の番号（show_syllabus の #番号）")]
    EssayId = Annotated[int, Field(description="エッセイの番号（list_essays の #番号）")]

    @server.tool(
        title="目次を見る",
        description=(
            "コースの目次（章と講義の枠）を、講義の #番号・状態（未作成／作成済み／既読）つきで"
            "表示します。★は IELTS に向けて特に大事な講義です。"
        ),
        annotations=ToolAnnotations(read_only_hint=True),
    )
    async def show_syllabus(course: CourseArg) -> str:
        async with make_api() as api:
            return await curriculum_tools.show_syllabus(api, course)

    @server.tool(
        title="次に書く講義",
        description=(
            "目次の順で、まだ本文のない講義の枠を返します。上から順に write_lesson で書きます。"
        ),
        annotations=ToolAnnotations(read_only_hint=True),
    )
    async def next_lessons_to_write(
        course: CourseArg,
        limit: Annotated[int, Field(ge=1, le=20, description="何件返すか")] = 3,
    ) -> str:
        async with make_api() as api:
            return await curriculum_tools.next_lessons_to_write(api, course, limit)

    @server.tool(
        title="講義を見る",
        description="講義の本文と補足・Q&A を表示します。",
        annotations=ToolAnnotations(read_only_hint=True),
    )
    async def show_lesson(lesson_id: LessonId) -> str:
        async with make_api() as api:
            return await curriculum_tools.show_lesson(api, lesson_id)

    @server.tool(title="講義を書く", description=WRITE_LESSON_DESCRIPTION, annotations=edits)
    async def write_lesson(
        lesson_id: LessonId,
        body: Annotated[str, Field(min_length=1, description="講義の本文（Markdown）")],
    ) -> str:
        async with make_api() as api:
            return await curriculum_tools.write_lesson(api, lesson_id, body)

    @server.tool(title="講義の枠を足す", description=ADD_LESSON_DESCRIPTION, annotations=writes)
    async def add_lesson(
        chapter_id: Annotated[int, Field(description="章の番号（show_syllabus の 章#）")],
        title: Annotated[str, Field(min_length=1, description="講義のタイトル（番号は入れない）")],
        goal: Annotated[str, Field(description="この講義で扱うこと（なぜ必要かも）")] = "",
        cefr: Annotated[str | None, Field(description="目安の CEFR（B1 や B1–B2）")] = None,
        after_lesson_id: Annotated[
            int | None, Field(description="この講義の後ろに入れる（省略で章の最後）")
        ] = None,
    ) -> str:
        async with make_api() as api:
            return await curriculum_tools.add_lesson(
                api, chapter_id, title=title, cefr=cefr, goal=goal, after_lesson_id=after_lesson_id
            )

    @server.tool(
        title="講義の枠を直す",
        description=(
            "講義のタイトル・CEFR・目的を直します（本文は write_lesson）。"
            "ユーザーが頼んだときだけ。"
        ),
        annotations=edits,
    )
    async def update_lesson(
        lesson_id: LessonId,
        title: Annotated[str | None, Field(description="新しいタイトル")] = None,
        cefr: Annotated[str | None, Field(description="新しい CEFR")] = None,
        goal: Annotated[str | None, Field(description="新しい目的")] = None,
    ) -> str:
        async with make_api() as api:
            return await curriculum_tools.update_lesson(
                api, lesson_id, title=title, cefr=cefr, goal=goal
            )

    @server.tool(
        title="講義を並べ替える",
        description=(
            "講義を章の中の別の位置（1が先頭）や、同じコースの別の章へ移します。"
            "番号は並び順から自動で振り直されます。ユーザーが頼んだときだけ。"
        ),
        annotations=edits,
    )
    async def move_lesson(
        lesson_id: LessonId,
        position: Annotated[int, Field(ge=1, description="移した先で何番目か（1が先頭）")],
        chapter_id: Annotated[int | None, Field(description="別の章へ移すときの章#")] = None,
    ) -> str:
        async with make_api() as api:
            return await curriculum_tools.move_lesson(
                api, lesson_id, position=position, chapter_id=chapter_id
            )

    @server.tool(
        title="講義を削除",
        description="講義の枠を本文ごと削除します。元に戻せないので、ユーザーがはっきり頼んだときだけ。",
        annotations=removes,
    )
    async def delete_lesson(lesson_id: LessonId) -> str:
        async with make_api() as api:
            return await curriculum_tools.delete_lesson(api, lesson_id)

    @server.tool(title="確認問題を作る", description=ADD_EXERCISES_DESCRIPTION, annotations=writes)
    async def add_exercises(
        lesson_id: LessonId,
        exercises: Annotated[
            list[curriculum_tools.ExerciseInput], Field(min_length=1, description="追加する問題")
        ],
    ) -> str:
        async with make_api() as api:
            return await curriculum_tools.add_exercises(api, lesson_id, exercises)

    @server.tool(
        title="確認問題を見る",
        description="講義の確認問題を、問#番号・形式・正解つきで表示します（重複の確認や見直しに）。",
        annotations=ToolAnnotations(read_only_hint=True),
    )
    async def show_exercises(lesson_id: LessonId) -> str:
        async with make_api() as api:
            return await curriculum_tools.show_exercises(api, lesson_id)

    @server.tool(
        title="確認問題を直す",
        description=(
            "問題の正解（認める答えの一覧）や解説を直します。ユーザーが「正しいのに不正解になった」"
            "と言ったときは、その答えを answers に足します。"
        ),
        annotations=edits,
    )
    async def update_exercise(
        exercise_id: Annotated[int, Field(description="問題の番号（show_exercises の 問#）")],
        answers: Annotated[
            list[str] | None, Field(description="認める答えの一覧（全部を置き換え）")
        ] = None,
        explanation: Annotated[str | None, Field(description="新しい解説")] = None,
    ) -> str:
        async with make_api() as api:
            return await curriculum_tools.update_exercise(
                api, exercise_id, answers=answers, explanation=explanation
            )

    @server.tool(
        title="確認問題を削除",
        description="問題を削除します（問題が不適切なとき、またはユーザーが頼んだとき）。",
        annotations=removes,
    )
    async def delete_exercise(
        exercise_id: Annotated[int, Field(description="問題の番号（show_exercises の 問#）")],
    ) -> str:
        async with make_api() as api:
            return await curriculum_tools.delete_exercise(api, exercise_id)

    @server.tool(
        title="弱点を見る",
        description=(
            "間違いが多い講義を、確認問題のミスと日記・エッセイの添削（講義番号つき）から多い順に返します。"
            "振り返りで、補習の講義（あなた専用の章）や復習の提案に使います。"
        ),
        annotations=ToolAnnotations(read_only_hint=True),
    )
    async def show_weak_points() -> str:
        async with make_api() as api:
            return await curriculum_tools.show_weak_points(api)

    @server.tool(
        title="今日のメニューを見る",
        description=SHOW_TODAY_DESCRIPTION,
        annotations=ToolAnnotations(read_only_hint=True),
    )
    async def show_today_menu() -> str:
        async with make_api() as api:
            return await today_tools.show_today_menu(api)

    @server.tool(
        title="週の振り返りを保存", description=SAVE_REVIEW_DESCRIPTION, annotations=writes
    )
    async def save_weekly_review(
        summary: Annotated[
            str, Field(min_length=1, description="今週の弱点と、足した補習など（Markdown）")
        ],
        focus: Annotated[str, Field(description="来週の重点（1〜2行）")] = "",
    ) -> str:
        async with make_api() as api:
            return await today_tools.save_weekly_review(api, summary, focus)

    @server.tool(
        title="過去の振り返りを見る",
        description="これまでの週の振り返り（弱点と来週の重点）を新しい順に返します。",
        annotations=ToolAnnotations(read_only_hint=True),
    )
    async def show_weekly_reviews(
        limit: Annotated[int, Field(ge=1, le=52, description="何週分")] = 4,
    ) -> str:
        async with make_api() as api:
            return await today_tools.show_weekly_reviews(api, limit)

    @server.tool(
        title="IELTS の話題を見る",
        description=(
            "IELTS 語彙の12の話題を、登録語数・未学習の語数つきで返します。"
            "topic_id を指定すると、その話題の登録済みの語の一覧も返します。"
        ),
        annotations=ToolAnnotations(read_only_hint=True),
    )
    async def show_ielts_topics(
        topic_id: Annotated[int | None, Field(description="話題の #番号（省略で全部）")] = None,
    ) -> str:
        async with make_api() as api:
            return await today_tools.show_ielts_topics(api, topic_id)

    @server.tool(
        title="IELTS の話題に語彙を登録",
        description=ADD_TOPIC_WORDS_DESCRIPTION,
        annotations=writes,
    )
    async def add_topic_words(
        topic_id: Annotated[int, Field(description="話題の #番号（show_ielts_topics）")],
        words: Annotated[list[WordInput], Field(min_length=1, description="登録する語")],
    ) -> str:
        async with make_api() as api:
            return await today_tools.add_topic_words(api, topic_id, words)

    @server.tool(
        title="講義に補足を残す",
        description=(
            "講義を読んだユーザーの質問と、あなたの答えを、講義の末尾の「補足・Q&A」に足します。"
            "講義について質問に答えたら、残すかどうか確かめずに保存して構いません。"
        ),
        annotations=writes,
    )
    async def add_lesson_note(
        lesson_id: LessonId,
        question: Annotated[str, Field(min_length=1, description="ユーザーの質問（要約可）")],
        answer: Annotated[str, Field(min_length=1, description="答え（Markdown）")],
    ) -> str:
        async with make_api() as api:
            return await curriculum_tools.add_lesson_note(api, lesson_id, question, answer)

    @server.tool(
        title="Writing のお題を追加", description=ADD_PROMPTS_DESCRIPTION, annotations=writes
    )
    async def add_writing_prompts(
        prompts: Annotated[list[PromptInput], Field(min_length=1, description="追加するお題")],
    ) -> str:
        async with make_api() as api:
            return await ielts_tools.add_writing_prompts(api, prompts)

    @server.tool(
        title="Writing のお題の一覧",
        description="保存したお題の一覧（新しい順・書いた回数つき）。新しいお題が重ならないように使います。",
        annotations=ToolAnnotations(read_only_hint=True),
    )
    async def list_writing_prompts(
        part: Annotated[WritingPart | None, Field(description="Task で絞り込む")] = None,
    ) -> str:
        async with make_api() as api:
            return await ielts_tools.list_writing_prompts(api, part)

    @server.tool(
        title="エッセイの一覧",
        description=(
            "アプリで提出された IELTS Writing のエッセイの一覧です。status=submitted で採点待ち、"
            "graded で採点済み（上達の振り返り用）。"
        ),
        annotations=ToolAnnotations(read_only_hint=True),
    )
    async def list_essays(
        status: Annotated[
            Literal["submitted", "graded"] | None,
            Field(description="submitted: 採点待ち / graded: 採点済み / 省略: すべて"),
        ] = "submitted",
    ) -> str:
        async with make_api() as api:
            return await ielts_tools.list_essays(api, status)

    @server.tool(
        title="エッセイを見る",
        description="エッセイ1つのお題・本文・語数・かかった時間と、採点済みなら採点結果を表示します。",
        annotations=ToolAnnotations(read_only_hint=True),
    )
    async def show_essay(essay_id: EssayId) -> str:
        async with make_api() as api:
            return await ielts_tools.show_essay(api, essay_id)

    @server.tool(title="エッセイを採点", description=GRADE_ESSAY_DESCRIPTION, annotations=edits)
    async def grade_essay(essay_id: EssayId, feedback: EssayFeedbackInput) -> str:
        async with make_api() as api:
            return await ielts_tools.grade_essay(api, essay_id, feedback)

    return server


def main() -> None:
    # httpx logs every request at INFO; keep Claude Desktop's server log readable.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    build_server().run("stdio")


if __name__ == "__main__":
    main()
