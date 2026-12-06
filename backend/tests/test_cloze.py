"""Blanking a word inside a sentence, whatever form the sentence uses it in."""

import pytest

from app.services.cloze import cloze_of, shape_like


def _blank(headword: str, sentence: str) -> str | None:
    found = cloze_of(headword, [(sentence, "訳")])
    return None if found is None else found.sentence


def test_the_word_as_written_is_blanked() -> None:
    assert cloze_of("exhausted", [("I'm exhausted.", "疲れた")]) == (
        "I'm _____.",
        "疲れた",
        "exhausted",
    )


def test_whole_words_only_case_insensitively() -> None:
    assert _blank("call it a day", "Let's Call it a day.") == "Let's _____."
    assert _blank("it", "Hit me.") is None


@pytest.mark.parametrize(
    ("headword", "sentence", "blanked"),
    [
        ("key", "Hold on, I need my keys.", "Hold on, I need my _____."),
        ("wear", "The kids wore me out.", "The kids _____ me out."),
        ("steal", "Your bike was stolen?", "Your bike was _____?"),
        ("interrupt", "He interrupts me.", "He _____ me."),
        ("freak out", "I'm freaking out.", "I'm _____."),
        ("make sense", "Oh, that makes sense.", "Oh, that _____."),
        ("have had enough", "I've had enough of this.", "I've _____ of this."),
    ],
)
def test_an_inflected_form_is_blanked(headword: str, sentence: str, blanked: str) -> None:
    assert _blank(headword, sentence) == blanked


def test_a_contraction_stays_and_the_rest_of_the_idiom_is_blanked() -> None:
    assert _blank("be about to", "It's about to rain.") == "It's _____ rain."
    assert _blank("be off for the day", "I'm off for the day.") == "I'm _____."


def test_placeholders_match_the_words_used_and_stay_visible() -> None:
    assert _blank("get on someone's nerves", "He gets on my nerves.") == "He _____ my _____."
    assert _blank("save someone", "You saved me.") == "You _____ me."
    assert (
        _blank("feel like doing", "I don't feel like going to work.")
        == "I don't _____ going to work."
    )
    assert _blank("get on someone's nerves", "It gets on Tom's nerves.") == "It _____ Tom's _____."


def test_an_object_may_split_a_phrasal_verb() -> None:
    assert _blank("throw away", "You're throwing that away?") == "You're _____ that _____?"


def test_the_written_form_is_preferred_over_an_inflected_one() -> None:
    found = cloze_of("dread", [("I'm dreading the meeting, I really dread Mondays.", "憂鬱")])
    assert found == ("I'm dreading the meeting, I really _____ Mondays.", "憂鬱", "dread")


def test_the_first_sentence_that_has_the_word_wins() -> None:
    found = cloze_of("eye", [("I'm sleepy.", "眠い"), ("I can barely keep my eyes open.", "目")])
    assert found == ("I can barely keep my _____ open.", "目", "eye")


def test_a_lone_contraction_is_not_a_match() -> None:
    assert _blank("be", "I'm tired.") is None


@pytest.mark.parametrize(
    ("headword", "sentence", "blanked"),
    [
        ("mix up", "I keep mixing them up.", "I keep _____ them _____."),
        ("crave", "I'm craving something hot.", "I'm _____ something hot."),
        ("be into", "I'm really into hiking.", "I'm really _____ hiking."),
        (
            "be supposed to",
            "Isn't that supposed to be a secret?",
            "Isn't that _____ be a secret?",
        ),
        ("get a tattoo", "Do people get tattoos here?", "Do people _____ here?"),
        (
            "land a job",
            "I want to land an engineering job.",
            "I want to _____ engineering _____.",
        ),
        ("let something slide", "They let 10 km over slide.", "They _____ 10 km over _____."),
        ("enjoy yourself", "Enjoy yourselves!", "_____ yourselves!"),
        ("How often do you ~?", "How often do you cook at home?", "_____ cook at home?"),
        (
            "Do you prefer A or B?",
            "Do you prefer tea or coffee?",
            "_____ tea _____ coffee?",
        ),
        ("Do you enjoy ~ing?", "Do you enjoy cooking?", "_____ cooking?"),
    ],
)
def test_more_idiom_shapes_are_blanked(headword: str, sentence: str, blanked: str) -> None:
    assert _blank(headword, sentence) == blanked


@pytest.mark.parametrize(
    ("headword", "sentence", "answer"),
    [
        ("throw away", "You're throwing that away?", "throw ___ away"),
        ("get on someone's nerves", "He gets on my nerves.", "get on ___ nerves"),
        ("mix up", "I keep mixing them up.", "mix ___ up"),
        # One blank: the headword as it is.
        ("freak out", "I'm freaking out.", "freak out"),
        ("be about to", "It's about to rain.", "be about to"),
    ],
)
def test_the_answer_has_a_gap_wherever_the_sentence_keeps_a_word(
    headword: str, sentence: str, answer: str
) -> None:
    found = cloze_of(headword, [(sentence, "訳")])
    assert found is not None
    assert found.answer == answer


def test_shape_like_puts_the_same_gaps_into_another_choice() -> None:
    assert shape_like("look after", 1) == "look ___ after"
    assert shape_like("put up with", 1) == "put ___ up with"
    assert shape_like("give", 1) is None
    assert shape_like("give", 0) == "give"


def test_shape_like_turns_placeholders_into_the_gaps() -> None:
    assert shape_like("give someone a break", 1) == "give ___ a break"
    assert shape_like("kick one's butt", 1) == "kick ___ butt"
    assert shape_like("let someone know", 1) == "let ___ know"
    # More gaps than placeholders: the rest go after the first words.
    assert shape_like("give someone a hand", 2) == "give ___ a ___ hand"
