"""The answers `MockLlm` gives while developing without an API key.

It answers the same JSON tasks as a real model from the sample word book: a phrase in the sample
gets its expressions, other text gets random sample phrases, and words get the
sample's meanings. Anything the sample doesn't know is marked 【モック】.
"""

import json
import random
import re
from functools import cache
from pathlib import Path
from typing import Any

from app.services.text_similarity import contains_japanese, same_text_key
from app.services.vocab_extract import _lemma, tokenize

MOCK = "【モック】"
# The task name `ai_service` uses for a word lookup; every other task is a translation.
WORD_TASK = "describe_word"
EXPLAIN_TASK = "explain_answer"
IPA_TASK = "transcribe_words"
CONFUSABLES_TASK = "list_confusables"
SAMPLE = Path(__file__).parent.parent / "mock_data" / "sample_wordbook.json"
RANDOM_PHRASES = 3
EXAMPLES = 3
CEFR_LEVELS = ["A1", "A2", "B1", "B2", "C1"]

_rng = random.Random()

Info = dict[str, str]


@cache
def _entries() -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = json.loads(SAMPLE.read_text(encoding="utf-8"))["entries"]
    return entries


@cache
def _dictionary() -> tuple[dict[str, list[Info]], dict[str, Info]]:
    """Headword → every distinct meaning in the sample, and surface form → its info."""
    by_headword: dict[str, list[Info]] = {}
    by_surface: dict[str, Info] = {}
    for entry in _entries():
        for expression in entry["expressions"]:
            for v in expression.get("vocabulary", []):
                infos = by_headword.setdefault(v["headword"].lower(), [])
                if all(i["meaning_ja"] != v["meaning_ja"] for i in infos):
                    infos.append(v)
                if v["kind"] == "word":
                    by_surface.setdefault(v["surface"].lower(), v)
    return by_headword, by_surface


def _vocabulary(text: str) -> list[Info]:
    """What the AI would list for `text`: every word, plus the sample's idioms in it."""
    by_headword, by_surface = _dictionary()
    found: dict[tuple[str, str], Info] = {}
    for token in tokenize(text):
        info = by_surface.get(token.lower())
        if info is None:
            lemma = _lemma(token)
            known = [i for i in by_headword.get(lemma.lower(), []) if i["kind"] == "word"]
            info = known[0] if known else _unknown(lemma)
        found.setdefault((info["kind"], info["headword"]), {**info, "surface": token})
    lower = text.lower()
    for infos in by_headword.values():
        idiom = infos[0]
        if idiom["kind"] == "idiom" and idiom["surface"].lower() in lower:
            found.setdefault(("idiom", idiom["headword"]), idiom)
    return list(found.values())


def _unknown(headword: str) -> Info:
    return {
        "surface": headword,
        "headword": headword,
        "kind": "word",
        "part_of_speech": "",
        "meaning_ja": f"{MOCK}{headword}",
        "cefr": "B1",
    }


def _random_expressions(count: int) -> list[dict[str, Any]]:
    entries = _rng.sample(_entries(), count)
    return [
        {**_tool_expression(_rng.choice(e["expressions"])), "nuance": f"{MOCK}ランダムな例"}
        for e in entries
    ]


def _tool_expression(expression: dict[str, Any]) -> dict[str, Any]:
    example = (expression.get("example_sentences") or [{}])[0]
    return {
        "english_text": expression["english_text"],
        "formality": expression["formality"],
        "nuance": expression.get("nuance") or "",
        "example_sentence": example.get("english_sentence", expression["english_text"]),
        "example_translation": example.get("japanese_translation", ""),
        "vocabulary": expression.get("vocabulary", []),
    }


def _scene_tags(schema: dict[str, Any], preferred: list[str]) -> list[str] | None:
    field = schema["properties"].get("scene_tags")
    if field is None:
        return None
    names: list[str] = field["items"]["enum"]
    picked = [name for name in preferred if name in names]
    return picked or [_rng.choice(names)]


def propose_expressions(text: str, schema: dict[str, Any]) -> dict[str, Any]:
    key = same_text_key(text)
    match = next((e for e in _entries() if same_text_key(e["japanese_text"]) == key), None)
    if match is not None:
        result: dict[str, Any] = {
            "japanese_text": match["japanese_text"],
            "expressions": [_tool_expression(e) for e in match["expressions"]],
        }
        tags = match.get("tags", [])
    elif contains_japanese(text):
        result = {"japanese_text": text, "expressions": _random_expressions(RANDOM_PHRASES)}
        tags = []
    else:
        same = next(
            (
                entry
                for entry in _entries()
                for e in entry["expressions"]
                if same_text_key(e["english_text"]) == key
            ),
            None,
        )
        japanese = same["japanese_text"] if same else f"{MOCK}「{text}」の日本語訳"
        first = {
            "english_text": text,
            "formality": "neutral",
            "nuance": f"{MOCK}入力した英語",
            "example_sentence": text,
            "example_translation": japanese,
            "vocabulary": _vocabulary(text),
        }
        result = {
            "japanese_text": japanese,
            "expressions": [first, *_random_expressions(RANDOM_PHRASES - 1)],
        }
        tags = same.get("tags", []) if same else []
    scenes = _scene_tags(schema, tags)
    if scenes is not None:
        result["scene_tags"] = scenes
    return result


def _sample_sentences(headword: str) -> list[tuple[str, str]]:
    """Sample phrases and examples that use the word, with their Japanese."""
    found: list[tuple[str, str]] = []
    for entry in _entries():
        for expression in entry["expressions"]:
            pairs = [(expression["english_text"], entry["japanese_text"])] + [
                (s["english_sentence"], s["japanese_translation"])
                for s in expression.get("example_sentences", [])
            ]
            for english, japanese in pairs:
                words = {t.lower() for t in tokenize(english)} | {
                    _lemma(t) for t in tokenize(english)
                }
                if headword in words and english not in (f[0] for f in found):
                    found.append((english, japanese))
    return found


def describe_word(text: str) -> dict[str, Any]:
    by_headword, by_surface = _dictionary()
    if contains_japanese(text):
        words = [i for infos in by_headword.values() for i in infos]
        exact = [i for i in words if i["meaning_ja"] == text.strip()]
        partial = [i for i in words if text.strip() in i["meaning_ja"]]
        headword = (exact or partial or [_rng.choice(words)])[0]["headword"]
    else:
        headword = re.sub(r"\s+", " ", text.strip()).lower()
        surface = by_surface.get(headword)
        if surface is not None and headword not in by_headword:
            headword = surface["headword"]
    infos = by_headword.get(headword.lower(), [])
    if infos:
        meanings = [
            {"part_of_speech": i["part_of_speech"], "meaning_ja": i["meaning_ja"]} for i in infos
        ]
        kind, cefr = infos[0]["kind"], infos[0]["cefr"]
        explanation = (
            f"{MOCK}「{headword}」は「{meanings[0]['meaning_ja']}」という意味でよく使われます。"
            "本物のAIなら、ここに使い方やニュアンス、似た語との違いが入ります。"
        )
    else:
        meanings = [{"part_of_speech": "", "meaning_ja": f"{MOCK}{headword}の意味"}]
        kind = "idiom" if " " in headword else "word"
        cefr = _rng.choice(CEFR_LEVELS)
        explanation = f"{MOCK}「{headword}」の説明。APIキーを設定すると本物のAIが説明します。"
    examples = _sample_sentences(headword.lower())[:EXAMPLES]
    templates = [
        (f'I looked up the word "{headword}" today.', f"今日「{headword}」という単語を調べた"),
        (f'Can you use "{headword}" in a sentence?', f"「{headword}」を使って文を作れる？"),
        (f'I want to remember "{headword}".', f"「{headword}」を覚えたい"),
    ]
    examples += templates[: EXAMPLES - len(examples)]
    return {
        "headword": headword,
        "kind": kind,
        "cefr": cefr,
        "japanese_text": meanings[0]["meaning_ja"],
        "meanings": meanings,
        "explanation": explanation,
        "examples": [{"english_sentence": e, "japanese_translation": j} for e, j in examples],
        # The word itself is described by `meanings`; listing it again would add the
        # examples' guess as a second meaning when the lookup is saved.
        "vocabulary": [
            v
            for v in _vocabulary(" ".join(e for e, _ in examples))
            if v["headword"].lower() != headword.lower()
        ],
    }


def explain_answer(question: str) -> dict[str, Any]:
    """A placeholder explanation that names the choices the question offered."""
    fields = dict(line.split(": ", 1) for line in question.splitlines() if ": " in line)
    answer = fields.get("正解", "")
    choices = [c for c in fields.get("選択肢", "").split(" / ") if c and c != answer]
    return {
        "point": f"{MOCK}正解は「{answer}」。APIキーを設定すると本物のAIが解説します。",
        "grammar": "",
        "why_not": [{"choice": c, "reason": f"{MOCK}「{c}」が違う理由"} for c in choices],
        "word_notes": f"{MOCK}「{answer}」の使い方",
        "related": [],
    }
