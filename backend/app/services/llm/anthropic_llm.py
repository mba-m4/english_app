import json
import logging
import re
from typing import Any

import anthropic

from app.schemas.ai import AiUsage
from app.services.llm.base import (
    CALL_FAILED,
    MAX_OUTPUT_TOKENS,
    NO_ANSWER,
    REFUSED,
    TRUNCATED,
    AiProviderError,
    ChatReply,
    ChatRequest,
    StructuredRequest,
    StructuredResult,
)

logger = logging.getLogger(__name__)

# Haiku 4.5 rejects the effort parameter; the newer models think by default.
MODELS_WITHOUT_EFFORT = {"claude-haiku-4-5"}

# A reply may call the tool, see its result and go on; this caps the round trips.
MAX_TOOL_ROUNDS = 3
TOOL_RESULT = "登録候補カードとしてユーザーに表示しました。登録するかはユーザーが選びます。"


# Seen with Haiku: a string parameter ends with "</name>" and the remaining
# parameters follow as raw tool-call markup instead of being sent as parameters.
_LEAK = re.compile(r"</(\w+)>\s*<parameter name=\"")
_LEAKED_PARAMETER = re.compile(
    r"<parameter name=\"(\w+)\">(.*?)(?:</parameter>\s*)?(?=<parameter name=|\Z)", re.S
)


def _leaked_value(raw: str) -> Any:
    raw = raw.strip()
    try:
        return json.loads(raw)
    except ValueError:
        return raw


def repair_tool_input(data: dict[str, Any]) -> dict[str, Any]:
    """Cut leaked parameters out of string values and use them where the real one is empty."""
    repaired = dict(data)
    for key, value in data.items():
        if not isinstance(value, str):
            continue
        leak = _LEAK.search(value)
        if leak is None:
            continue
        repaired[key] = value[: leak.start()].rstrip()
        for name, raw in _LEAKED_PARAMETER.findall(value[leak.end() - len('<parameter name="') :]):
            if not repaired.get(name):
                repaired[name] = _leaked_value(raw)
    return repaired


def _effort(model: str) -> dict[str, Any]:
    # The tasks are simple: low effort keeps them quick and cheap.
    return {} if model in MODELS_WITHOUT_EFFORT else {"output_config": {"effort": "low"}}


def _no_answer(stop_reason: object) -> AiProviderError:
    if stop_reason == "refusal":
        return AiProviderError(REFUSED)
    if stop_reason == "max_tokens":
        return AiProviderError(TRUNCATED)
    return AiProviderError(NO_ANSWER)


class AnthropicLlm:
    """Answers through a strict tool whose input schema is the requested JSON schema."""

    def __init__(self, client: anthropic.Anthropic) -> None:
        self._client = client

    def generate(self, request: StructuredRequest) -> StructuredResult:
        tool = {
            "name": request.name,
            "description": request.description,
            "strict": True,
            "input_schema": request.schema,
        }
        # tool_choice stays "auto": forced tool use is rejected by newer models, so the
        # system prompt asks for the tool and strict mode keeps its input schema-valid.
        system = f"{request.system}\n必ず {request.name} ツールを呼び出して答えてください。"
        options = _effort(request.model)
        try:
            response = self._client.messages.create(
                model=request.model,
                max_tokens=MAX_OUTPUT_TOKENS,
                system=system,
                tools=[tool],  # type: ignore[list-item]
                messages=[{"role": "user", "content": request.text}],
                **options,
            )
        except anthropic.APIError as exc:
            logger.warning("Anthropic %s failed: %s", request.name, exc)
            raise AiProviderError(CALL_FAILED) from exc

        tool_input = next(
            (b.input for b in response.content if b.type == "tool_use" and b.name == request.name),
            None,
        )
        if not isinstance(tool_input, dict):
            stop_reason = getattr(response, "stop_reason", None)
            logger.warning(
                "Anthropic %s gave no tool call (stop_reason=%s)", request.name, stop_reason
            )
            raise _no_answer(stop_reason)
        usage = AiUsage(
            input_tokens=response.usage.input_tokens, output_tokens=response.usage.output_tokens
        )
        return StructuredResult(data=repair_tool_input(tool_input), usage=usage)

    def chat(self, request: ChatRequest) -> ChatReply:
        tool = {
            "name": request.tool.name,
            "description": request.tool.description,
            "strict": True,
            "input_schema": request.tool.schema,
        }
        messages: list[Any] = [{"role": t.role, "content": t.text} for t in request.history]
        texts: list[str] = []
        tool_inputs: list[dict[str, Any]] = []
        input_tokens = output_tokens = 0
        stop_reason: object = None
        for _ in range(MAX_TOOL_ROUNDS):
            try:
                response = self._client.messages.create(
                    model=request.model,
                    max_tokens=MAX_OUTPUT_TOKENS,
                    system=request.system,
                    tools=[tool],  # type: ignore[list-item]
                    messages=messages,
                    **_effort(request.model),
                )
            except anthropic.APIError as exc:
                logger.warning("Anthropic chat failed: %s", exc)
                raise AiProviderError(CALL_FAILED) from exc
            input_tokens += response.usage.input_tokens
            output_tokens += response.usage.output_tokens
            stop_reason = getattr(response, "stop_reason", None)
            texts += [
                b.text.strip() for b in response.content if b.type == "text" and b.text.strip()
            ]
            uses = [
                b for b in response.content if b.type == "tool_use" and b.name == request.tool.name
            ]
            tool_inputs += [b.input for b in uses if isinstance(b.input, dict)]
            if stop_reason != "tool_use" or not uses:
                break
            # The thinking and tool blocks go back as they came, then the tool's result.
            messages = [
                *messages,
                {"role": "assistant", "content": response.content},
                {
                    "role": "user",
                    "content": [
                        {"type": "tool_result", "tool_use_id": b.id, "content": TOOL_RESULT}
                        for b in uses
                    ],
                },
            ]
        if not texts and not tool_inputs:
            logger.warning("Anthropic chat gave no reply (stop_reason=%s)", stop_reason)
            raise _no_answer(stop_reason)
        return ChatReply(
            text="\n\n".join(texts),
            tool_inputs=tool_inputs,
            usage=AiUsage(input_tokens=input_tokens, output_tokens=output_tokens),
        )
