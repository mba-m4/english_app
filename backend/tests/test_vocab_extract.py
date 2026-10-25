from app.services.vocab_extract import extract_lemmas, tokenize


def test_tokenize_splits_words_and_drops_punctuation() -> None:
    assert tokenize("Let's just order pizza!") == ["Let", "us", "just", "order", "pizza"]


def test_tokenize_expands_contractions() -> None:
    assert tokenize("I'm beat, don't you think?") == [
        "I",
        "am",
        "beat",
        "do",
        "not",
        "you",
        "think",
    ]
    assert tokenize("I can't. We won't.") == ["I", "can", "not", "We", "will", "not"]
    assert tokenize("You're right, I've seen it, they'll come") == [
        "You", "are", "right", "I", "have", "seen", "it", "they", "will", "come"
    ]  # fmt: skip


def test_tokenize_handles_curly_apostrophes() -> None:
    assert tokenize("I’m tired") == ["I", "am", "tired"]


def test_tokenize_drops_possessive_s_and_numbers() -> None:
    assert tokenize("Tom's car costs 300 dollars") == ["Tom", "car", "costs", "dollars"]


def test_tokenize_keeps_hyphenated_words_whole() -> None:
    assert tokenize("a well-known place") == ["a", "well-known", "place"]


def test_extract_lemmas_reduces_to_lowercase_dictionary_form() -> None:
    assert extract_lemmas("He was getting on my nerves.") == [
        "he",
        "be",
        "get",
        "on",
        "my",
        "nerve",
    ]


def test_extract_lemmas_keeps_the_pronoun_i_capitalised() -> None:
    assert extract_lemmas("i'm happy") == ["I", "be", "happy"]


def test_extract_lemmas_leaves_pronouns_as_written() -> None:
    assert extract_lemmas("Tell us") == ["tell", "us"]


def test_extract_lemmas_dedupes_in_first_seen_order() -> None:
    assert extract_lemmas("I am, I was, I will be") == ["I", "be", "will"]


def test_extract_lemmas_prefers_the_ai_headword_for_a_surface_form() -> None:
    # simplemma would give "exhaust"; the AI knows this is the adjective "exhausted".
    assert extract_lemmas("I'm exhausted.", headwords={"exhausted": "exhausted"}) == [
        "I",
        "be",
        "exhausted",
    ]


def test_extract_lemmas_matches_ai_surface_forms_case_insensitively() -> None:
    assert extract_lemmas("Exhausted again.", headwords={"Exhausted": "exhausted"}) == [
        "exhausted",
        "again",
    ]


def test_single_letters_other_than_a_and_i_are_not_words() -> None:
    assert tokenize("See you at 7 p.m., a friend and I") == [
        "See",
        "you",
        "at",
        "a",
        "friend",
        "and",
        "I",
    ]
