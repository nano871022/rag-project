import json
import re
from typing import Any

from logging_utils import log_debug


class ResponseTypeAgent:
    """Determines whether the user likely needs a code-oriented answer or a plain-text response."""

    def __init__(self, llm_client: Any):
        self.llm = llm_client

    def _call_llm(self, prompt: str) -> str:
        if hasattr(self.llm, "llm_generate"):
            return self.llm.llm_generate(prompt)
        if hasattr(self.llm, "generate"):
            return self.llm.generate(prompt)
        return ""

    def classify_response_type(self, user_query: str) -> str:
        prompt = f"""
        <role>You are a response-type classifier.</role>
        <task>
        Determine what kind of answer the user is likely asking for.
        Return exactly one of these values:
        - code
        - explanation
        - summary
        - list
        - direct_answer
        - mixed
        </task>
        <user_request>
        {user_query}
        </user_request>

        Return a JSON object with exactly this field:
        {{"response_type": "code|explanation|summary|list|direct_answer|mixed"}}
        """

        raw_result = self._call_llm(prompt).strip()
        if not raw_result:
            return "direct_answer"

        try:
            cleaned = raw_result
            if cleaned.startswith("```"):
                cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
                cleaned = re.sub(r"\s*```$", "", cleaned)
            payload = json.loads(cleaned)
        except (json.JSONDecodeError, TypeError):
            return "direct_answer"

        response_type = str(payload.get("response_type") or "direct_answer").strip().lower()
        return response_type if response_type in {"code", "explanation", "summary", "list", "direct_answer", "mixed"} else "direct_answer"


class ResponseValidationAgent:
    """Validates whether a generated answer directly satisfies the user's request."""

    def __init__(self, llm_client: Any):
        self.llm = llm_client

    def _call_llm(self, prompt: str) -> str:
        if hasattr(self.llm, "llm_generate"):
            return self.llm.llm_generate(prompt)
        if hasattr(self.llm, "generate"):
            return self.llm.generate(prompt)
        return ""

    def validate_response(self, user_query: str, response: str, expected_response_type: str | None = None) -> tuple[bool, str]:
        expected_response_type = expected_response_type or "direct_answer"
        prompt = f"""
        <role>You are a strict reviewer of assistant responses.</role>
        <task>
        Decide whether the assistant response directly and fully answers the user's request.
        A good answer should be specific, relevant, and complete enough to satisfy the request.
        If the answer is vague, generic, or does not address the user's request, mark it invalid.
        If the expected response type is not code, do not require a code snippet unless the user explicitly asked for one.
        </task>
        <user_request>
        {user_query}
        </user_request>
        <expected_response_type>
        {expected_response_type}
        </expected_response_type>
        <assistant_response>
        {response}
        </assistant_response>

        Return a JSON object with exactly these fields:
        {{"is_valid": true/false, "reason": "short explanation", "suggested_improvement": "short improvement suggestion"}}
        """

        raw_result = self._call_llm(prompt).strip()
        log_debug("----------------------------------------------------------------------------------")
        log_debug(f"[VALIDATION] UserRequest: {user_query}")
        log_debug(f"[VALIDATION] AssistantResponse: {response}")
        log_debug(f"[VALIDATION] Raw validation result: {raw_result}")
        log_debug("----------------------------------------------------------------------------------")
        if not raw_result:
            return True, "No validation feedback received from the model."

        try:
            cleaned = raw_result
            if cleaned.startswith("```"):
                cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
                cleaned = re.sub(r"\s*```$", "", cleaned)
            payload = json.loads(cleaned)
        except (json.JSONDecodeError, TypeError):
            return True, "Validation response could not be parsed; allowing the answer through."

        is_valid = bool(payload.get("is_valid", True))
        reason = str(payload.get("reason") or "The response satisfies the request.")
        return is_valid, reason
