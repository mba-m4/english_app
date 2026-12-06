"""The model sometimes writes the next tool parameters inside a string parameter."""

from app.services.llm.anthropic_llm import repair_tool_input


def test_leaked_parameters_are_cut_out_and_used() -> None:
    leaked = {
        "point": "p",
        "word_notes": 'コアイメージ。</word_notes>\n<parameter name="related">'
        '[{"expression": "load", "note": "荷"}]',
        "related": [],
    }

    assert repair_tool_input(leaked) == {
        "point": "p",
        "word_notes": "コアイメージ。",
        "related": [{"expression": "load", "note": "荷"}],
    }


def test_a_parameter_that_was_also_sent_properly_is_kept() -> None:
    leaked = {
        "word_notes": 'x</word_notes>\n<parameter name="related">[{"expression": "a"}]',
        "related": [{"expression": "b"}],
    }

    assert repair_tool_input(leaked)["related"] == [{"expression": "b"}]


def test_a_leaked_string_parameter_and_closing_tags_are_handled() -> None:
    leaked = {
        "a": 'one</a>\n<parameter name="b">two</parameter>\n<parameter name="c">[1]</parameter>',
        "b": "",
    }

    assert repair_tool_input(leaked) == {"a": "one", "b": "two", "c": [1]}


def test_clean_input_is_untouched() -> None:
    clean = {"a": "x <b>bold</b> y", "n": [1]}

    assert repair_tool_input(clean) == clean
