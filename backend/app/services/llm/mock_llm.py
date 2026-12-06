import re

from app.schemas.ai import AiUsage
from app.services import mock_ai
from app.services.llm.base import ChatReply, ChatRequest, StructuredRequest, StructuredResult


class MockLlm:
    """Development stand-in used while no API key is set; answers from the sample."""

    def generate(self, request: StructuredRequest) -> StructuredResult:
        if request.name == mock_ai.WORD_TASK:
            data = mock_ai.describe_word(request.text)
        elif request.name == mock_ai.EXPLAIN_TASK:
            data = mock_ai.explain_answer(request.text)
        elif request.name in (mock_ai.IPA_TASK, mock_ai.CONFUSABLES_TASK):
            # No real pronunciations without an API key: leave them empty.
            data = {"words": []}
        else:
            data = mock_ai.propose_expressions(request.text, request.schema)
        return StructuredResult(data=data, usage=AiUsage(input_tokens=0, output_tokens=0))

    def chat(self, request: ChatRequest) -> ChatReply:
        last = request.history[-1].text if request.history else ""
        reply = ChatReply(
            text=f"（モックAI）「{last}」ですね。APIキーを設定すると本物のAIが答えます。",
            tool_inputs=[],
            usage=AiUsage(input_tokens=0, output_tokens=0),
        )
        match = re.search(r"([A-Za-z][A-Za-z' -]*?)\s*(?:を|も)?登録", last)
        if not match:
            return reply
        headword = match.group(1).strip().lower()
        word = {
            "kind": "idiom" if " " in headword else "word",
            "headword": headword,
            "part_of_speech": "",
            "meaning_ja": "（モック）意味",
            "cefr": "B1",
            "example_sentence": f"This is an example with {headword}.",
            "example_translation": f"{headword} を使った例文です。",
        }
        return ChatReply(text=reply.text, tool_inputs=[{"words": [word]}], usage=reply.usage)
