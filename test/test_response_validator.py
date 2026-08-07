import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agents.response_validator import ResponseValidationAgent
from agents.validator import CodeValidationAgent


class StubLLM:
    def __init__(self, response: str):
        self._response = response

    def llm_generate(self, prompt: str) -> str:
        return self._response

    def generate(self, prompt: str) -> str:
        return self._response


def test_response_validator_marks_incomplete_answer_as_invalid():
    agent = ResponseValidationAgent(StubLLM('{"is_valid": false, "reason": "The answer is too vague and does not directly answer the request.", "suggested_improvement": "Provide a concrete answer."}'))

    is_valid, reason = agent.validate_response(
        "What dependencies are used in the app project?",
        "The project is large and has several modules.",
    )

    assert is_valid is False
    assert "vague" in reason.lower() or "directly answer" in reason.lower()


def test_response_validator_accepts_a_direct_answer():
    agent = ResponseValidationAgent(StubLLM('{"is_valid": true, "reason": "The answer directly addresses the request.", "suggested_improvement": ""}'))

    is_valid, reason = agent.validate_response(
        "What dependencies are used in the app project?",
        "The project uses Retrofit, Coroutines, and Room for local storage.",
    )

    assert is_valid is True
    assert reason


class RecordingLLM:
    def __init__(self):
        self.calls = []

    def llm_generate(self, prompt: str) -> str:
        self.calls.append(prompt)
        return "fixed code"

    def generate(self, prompt: str) -> str:
        self.calls.append(prompt)
        return "fixed code"


def test_code_validation_agent_skips_non_java_kotlin_responses():
    llm = RecordingLLM()
    agent = CodeValidationAgent(llm)

    result = agent.validate_and_fix("This is a natural language answer, not code.")

    assert result == "This is a natural language answer, not code."
    assert llm.calls == []


def test_code_validation_agent_validates_java_or_kotlin_code():
    llm = RecordingLLM()
    agent = CodeValidationAgent(llm)

    result = agent.validate_and_fix("```kotlin\nfun main() {}\n```")

    assert result == "fixed code"
    assert len(llm.calls) == 1
