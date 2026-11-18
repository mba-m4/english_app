from app.schemas.ai import AiUsage
from app.services import mock_ai
from app.services.llm.base import StructuredRequest, StructuredResult


class MockLlm:
    """Development stand-in used while no API key is set; answers from the sample."""

    def generate(self, request: StructuredRequest) -> StructuredResult:
        if request.name == mock_ai.WORD_TASK:
            data = mock_ai.describe_word(request.text)
        else:
            data = mock_ai.propose_expressions(request.text, request.schema)
        return StructuredResult(data=data, usage=AiUsage(input_tokens=0, output_tokens=0))
