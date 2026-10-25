"""Fill the word book from phrases saved before it existed.

Usage: uv run python -m app.scripts.backfill_vocab
"""

from app.core.db import SessionLocal
from app.services.vocab_service import backfill_from_entries


def main() -> None:
    with SessionLocal() as db:
        added = backfill_from_entries(db)
    print(f"単語帳に {added} 件追加しました")


if __name__ == "__main__":
    main()
