from app.core.config import Settings


def test_ai_calls_get_a_minute_so_long_multi_sentence_inputs_finish() -> None:
    # A three-sentence input took 26s on Haiku 5.5 (2026-11-23); 30s was too tight.
    assert Settings.model_fields["ai_timeout_seconds"].default == 60.0
