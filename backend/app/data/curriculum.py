"""The grammar syllabus (CEFR A2–C1), as in docs/curriculum.md.

Checked against the British Council / EAQUALS Core Inventory for General English; lessons are
laid out as empty slots and Claude Desktop writes each one later.
"""

# (chapter title, [(lesson title, CEFR, focus)]); focus marks what matters most for IELTS.
GRAMMAR_SYLLABUS: list[tuple[str, list[tuple[str, str, bool]]]] = [
    (
        "文の基本",
        [
            ("文型と語順", "A2", False),
            ("品詞と語の位置", "A2", False),
            ("主語と動詞の一致", "B1", True),
            ("疑問文・否定文・付加疑問", "A2–B1", False),
            ("間接疑問", "B1", False),
            ("命令文", "A2", False),
        ],
    ),
    (
        "時制",
        [
            ("現在形と現在進行形・状態動詞", "A2", False),
            ("過去形と過去進行形", "A2", False),
            ("現在完了", "B1", True),
            ("現在完了と過去形の使い分け", "B1", True),
            ("現在完了進行形", "B1", False),
            ("過去完了・過去完了進行形", "B1–B2", False),
            ("物語の時制：過去形・過去進行形・過去完了の組み合わせ", "B2", True),
            ("未来の表し方（will / going to / 進行形 / 現在形）", "A2–B1", False),
            ("未来進行形・未来完了・未来完了進行形", "B1–B2", False),
            ("時・条件を表す節の中の時制", "B1", False),
            ("時制の一致と話法", "B1–B2", False),
        ],
    ),
    (
        "助動詞",
        [
            ("能力・許可・依頼（can / could / may）", "A2", False),
            ("義務・必要（must / have to / should / need）", "A2–B1", False),
            ("推量と確率（must / might / can't、probably / likely）", "B1–B2", False),
            (
                "助動詞＋完了形（should have / must have / can't have / needn't have）",
                "B1–C1",
                True,
            ),
            ("used to / would / be used to", "B1–B2", False),
        ],
    ),
    (
        "受動態",
        [
            ("受動態の基本", "B1", False),
            ("進行形・完了形・助動詞の受動態", "B1–B2", False),
            ("不定詞・動名詞の受動態（to be done / being done）", "C1", False),
            ("It is said that / be said to", "B2", True),
            ("have something done", "B2", False),
        ],
    ),
    (
        "名詞・冠詞・限定詞",
        [
            ("可算・不可算", "A2–B1", False),
            ("冠詞 a / the / 無冠詞", "B1–B2", True),
            ("数量詞（much / many / few / little）", "A2–B1", False),
            ("all / both / each / either / neither / none", "B1", False),
            ("所有格（'s / s' / of）", "A2", False),
            ("代名詞と one / ones", "B1", False),
        ],
    ),
    (
        "形容詞・副詞・比較",
        [
            ("-ed / -ing 形容詞", "B1", False),
            ("副詞と頻度・時・場所の副詞句の位置", "A2–B1", False),
            ("比較級・最上級", "A2–B1", False),
            ("比較の応用（the more…, as…as, far / much＋比較級）", "B2", True),
            ("so / such・too / enough と強意語", "B1", False),
        ],
    ),
    (
        "不定詞と動名詞",
        [
            ("不定詞の3用法", "B1", False),
            ("to do と doing の使い分け（like / want / stop / remember / try）", "A2–B2", True),
            ("前置詞＋動名詞（look forward to）", "B1–B2", False),
            ("使役動詞・知覚動詞", "B1–B2", False),
            ("完了不定詞・意味上の主語", "B2", False),
        ],
    ),
    (
        "分詞",
        [
            ("名詞を修飾する分詞", "B1", False),
            ("分詞構文", "B2", True),
            ("with＋名詞＋分詞", "B2", False),
        ],
    ),
    (
        "関係詞",
        [
            ("who / which / that", "B1", False),
            ("whose・前置詞＋which", "B2", False),
            ("制限用法と非制限用法", "B2", True),
            ("関係副詞（where / when / why）", "B1–B2", False),
            ("what・複合関係詞（whatever など）", "B2", False),
            ("関係詞節の省略", "C1", False),
        ],
    ),
    (
        "条件文と仮定法",
        [
            ("第0・第1条件", "A2–B1", False),
            ("仮定法過去（第2条件）", "B1", False),
            ("仮定法過去完了（第3条件）", "B1–B2", True),
            ("混合条件", "B2–C1", False),
            ("wish / if only / It's time", "B2–C1", False),
            ("unless / provided / as long as / in case", "B2", False),
        ],
    ),
    (
        "接続詞",
        [
            ("等位接続詞と従属接続詞", "B1", False),
            ("譲歩（although / despite の品詞の違い）", "B1–B2", True),
            ("原因・結果（because / due to / so…that）", "B1–B2", False),
            ("目的（so that / in order to）", "B1", False),
            ("対比（while / whereas）", "B2", False),
        ],
    ),
    (
        "名詞節・強調・倒置",
        [
            ("that 節・whether 節", "B1–B2", False),
            ("名詞化", "B2–C1", True),
            ("強調構文（It is…that / What…is）", "B2–C1", False),
            ("倒置（Not only / Rarely / Only when）", "C1", False),
            ("省略と代用（so / not / do so）", "B2–C1", False),
        ],
    ),
    (
        "前置詞と句動詞",
        [
            ("時・場所・移動の前置詞", "A2–B1", False),
            ("形容詞・動詞と組む前置詞", "B1–B2", True),
            ("句動詞の基本", "A2–B1", False),
            ("句動詞の分離（turn it down）", "B2–C1", False),
        ],
    ),
    (
        "IELTS ライティングのための文法",
        [
            ("断定を避ける言い方（may / tend to / it could be argued）", "B2–C1", True),
            ("複文の組み立て方（GRA の「文の幅」）", "B2", True),
            ("日本人に多い誤りの総点検", "B1–B2", True),
            ("句読点（カンマ・セミコロン・コロン）", "B2", False),
            ("硬い書き言葉と話し言葉の違い", "B2–C1", False),
            ("総復習：時制と助動詞を混ぜて使う", "C1", False),
        ],
    ),
]

# Remedial lessons Claude adds for the learner's own weak points.
PERSONAL_CHAPTER = "あなた専用"

# IELTS General Training: a chapter per part, keyed by the part, with its lesson slots
# (title, CEFR) that Claude Desktop writes in order. Each part opens with its overview.
IELTS_SYLLABUS: list[tuple[str, str, list[tuple[str, str]]]] = [
    (
        "writing_task1",
        "Writing Task 1",
        [
            ("Task 1（手紙）の全体像と書き方の手順", "B1–B2"),
            ("手紙のトーン：formal / semi-formal / informal", "B1–B2"),
            ("書き出しと結びの決まった言い方", "B1"),
            ("苦情・お願いの手紙", "B1–B2"),
            ("お礼・招待・謝罪の手紙", "B1–B2"),
            ("3つの箇条書きを漏れなく広げる", "B2"),
        ],
    ),
    (
        "writing_task2",
        "Writing Task 2",
        [
            ("Task 2 の全体像と書き方の手順", "B1–B2"),
            ("opinion 型の書き方", "B2"),
            ("discussion 型の書き方", "B2"),
            ("advantages 型の書き方", "B2"),
            ("problem_solution 型の書き方", "B2"),
            ("two_part 型の書き方", "B2"),
            ("序論：問題文の言い換えと立場の示し方", "B2"),
            ("本論の段落：主張 → 理由 → 具体例", "B2"),
            ("結論の書き方", "B2"),
            ("つなぎ言葉と段落のつながり（CC）", "B2"),
            ("バンド7の語彙：言い換えとコロケーション（LR）", "B2–C1"),
        ],
    ),
    (
        "reading_section1",
        "Reading Section 1",
        [
            ("Reading（GT）の全体像と Section 1 の解き方", "B1"),
            ("スキャニング：広告・時刻表から素早く探す", "B1"),
            ("True / False / Not Given", "B1–B2"),
        ],
    ),
    (
        "reading_section2",
        "Reading Section 2",
        [
            ("Section 2：仕事の文書の読み方", "B1–B2"),
            ("見出しを選ぶ問題（Matching Headings）", "B2"),
            ("文・要約の穴埋め", "B2"),
        ],
    ),
    (
        "reading_section3",
        "Reading Section 3",
        [
            ("Section 3：長文の読み方と時間配分", "B2"),
            ("言い換えを見抜く", "B2–C1"),
            ("選択問題と Matching Information", "B2–C1"),
        ],
    ),
    (
        "listening_part1",
        "Listening Part 1",
        [
            ("Listening の全体像と Part 1 の解き方", "B1"),
            ("数字・綴り・日付の聞き取り", "B1"),
        ],
    ),
    (
        "listening_part2",
        "Listening Part 2",
        [
            ("Part 2：案内・説明の聞き方", "B1–B2"),
            ("地図・図の問題", "B1–B2"),
        ],
    ),
    (
        "listening_part3",
        "Listening Part 3",
        [
            ("Part 3：複数人の会話の聞き方", "B2"),
            ("意見の違いと言い換えの聞き取り", "B2"),
        ],
    ),
    (
        "listening_part4",
        "Listening Part 4",
        [
            ("Part 4：講義の聞き方とメモの取り方", "B2"),
            ("要約・ノートを完成させる問題", "B2–C1"),
        ],
    ),
    (
        "speaking_part1",
        "Speaking Part 1",
        [
            ("Speaking の全体像と採点基準", "B1–B2"),
            ("Part 1：身近な質問に2〜3文で答える", "B1"),
        ],
    ),
    (
        "speaking_part2",
        "Speaking Part 2",
        [
            ("Part 2：1分の準備でメモを作る", "B1–B2"),
            ("2分話し続ける組み立て方", "B2"),
        ],
    ),
    (
        "speaking_part3",
        "Speaking Part 3",
        [
            ("Part 3：意見を理由と例で広げる", "B2"),
            ("抽象的な質問への答え方", "B2–C1"),
        ],
    ),
]

# IELTS topics for vocabulary (Japanese name, English name), in the order they are taken.
IELTS_TOPICS: list[tuple[str, str]] = [
    ("教育", "Education"),
    ("環境", "Environment"),
    ("技術", "Technology"),
    ("健康", "Health"),
    ("仕事", "Work"),
    ("都市", "Cities"),
    ("犯罪と法", "Crime and Law"),
    ("政府と社会", "Government and Society"),
    ("メディア", "Media"),
    ("文化と旅行", "Culture and Travel"),
    ("家族", "Family"),
    ("消費", "Consumerism"),
]
