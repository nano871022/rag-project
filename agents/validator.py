import re


class CodeValidationAgent:

    def __init__(self, llm_client):
        self.llm = llm_client

    def _call_llm(self, prompt: str) -> str:
        if hasattr(self.llm, "llm_generate"):
            return self.llm.llm_generate(prompt)
        if hasattr(self.llm, "generate"):
            return self.llm.generate(prompt)
        return ""

    @staticmethod
    def _looks_like_java_or_kotlin_code(content: str) -> bool:
        if not content or not isinstance(content, str):
            return False

        stripped = content.strip()
        if not stripped:
            return False

        code_markers = ["class ", "fun ", "val ", "var ", "public ", "private ", "interface ", "object ", "package ", "import "]
        java_kotlin_patterns = [
            r"```(?:java|kotlin)",
            r"\b(class|interface|enum|object|fun|val|var|public|private|package|import)\b",
        ]

        if any(marker in stripped for marker in code_markers):
            return True

        return any(re.search(pattern, stripped, re.IGNORECASE) for pattern in java_kotlin_patterns)

    def validate_and_fix(self, generate_code: str) -> str:
        if not self._looks_like_java_or_kotlin_code(generate_code):
            return generate_code

        prompt = f"""
        <role>You are a strict Kotlin linter for Android local-first applications.</role>
        <task>
        Review the following code. Check:
        1. Do not use non-standard external libraries.
        2. Ensure thread safety and coroutines are handled correctly if a local database is used.
        3. Fix any obvious syntax or logic errors.
        </task>
        <code_to_check>
        {generate_code}
        </code_to_check>

        Respond with only the corrected code inside a block ```kotlin.
        """
        validated_code = self._call_llm(prompt)
        return validated_code.strip() if validated_code else generate_code