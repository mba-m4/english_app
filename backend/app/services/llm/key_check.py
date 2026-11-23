"""Check an API key by listing the provider's models: free, no tokens are used."""

import logging
from typing import Protocol

import anthropic
from google import genai

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 15.0
WRONG_KEY = "キーが正しくありません。コピーし直して保存してください"
UNREACHABLE = "接続できませんでした。ネットワークを確認してください"


class KeyChecker(Protocol):
    def __call__(self, provider: str, key: str) -> str | None:
        """None when the key works, else why it doesn't (in Japanese)."""
        ...


def check_api_key(provider: str, key: str) -> str | None:
    try:
        if provider == "anthropic":
            anthropic.Anthropic(api_key=key, timeout=TIMEOUT_SECONDS).models.list(limit=1)
        else:
            next(iter(genai.Client(api_key=key).models.list()), None)
    except anthropic.AuthenticationError:
        return WRONG_KEY
    except anthropic.APIConnectionError:
        return UNREACHABLE
    except Exception as exc:  # noqa: BLE001 - every SDK error becomes a message
        logger.info("%s key check failed: %s", provider, exc)
        text = str(exc)
        if "API key" in text or "401" in text or "403" in text or "PERMISSION" in text:
            return WRONG_KEY
        return UNREACHABLE
    return None
