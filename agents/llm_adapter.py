import os
from typing import Any


class LocalLLMAdapter:
    def __init__(self, client, config: dict[str, Any]):
        self.client = client
        self.config = config
        self._candidate_models = []
        for entry in [
            config.get("models"),
            config.get("model"),
            os.getenv("LM_STUDIO_MODEL"),
            os.getenv("LLM_MODEL"),
            "qwen",
            "qwen2.5",
            "mistral",
            "phi-3",
        ]:
            if isinstance(entry, list):
                self._candidate_models.extend([item for item in entry if item])
            elif entry:
                self._candidate_models.append(str(entry))
        self._candidate_models = list(dict.fromkeys(self._candidate_models))

    def _call(self, prompt: str) -> str:
        last_error = None
        for model_name in self._candidate_models:
            try:
                response = self.client.chat.completions.create(
                    model=model_name,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=self.config.get("temperature", 0.2),
                    max_tokens=self.config.get("max_tokens", 512),
                )
                content = response.choices[0].message.content or ""
                if content:
                    return content
            except Exception as exc:
                last_error = exc
                print(f"[LLM] Model '{model_name}' unavailable: {exc}")

        fallback = (
            "The local language model is currently unavailable. "
            "Please load a model in LM Studio or set LM_STUDIO_MODEL."
        )
        if last_error:
            print(f"[LLM] Falling back to a safe message: {fallback}")
        return fallback

    def complete(self, messages: list[dict], tools=None, tool_choice="auto") -> Any:
        last_error = None
        for model_name in self._candidate_models:
            try:
                payload: dict[str, Any] = {
                    "model": model_name,
                    "messages": messages,
                    "temperature": self.config.get("temperature", 0.2),
                    "max_tokens": self.config.get("max_tokens", 512),
                }
                if tools is not None:
                    payload["tools"] = tools
                if tool_choice is not None:
                    payload["tool_choice"] = tool_choice
                return self.client.chat.completions.create(**payload)
            except Exception as exc:
                last_error = exc
                print(f"[LLM] Request failed for '{model_name}': {exc}")

        raise RuntimeError(f"Unable to contact configured LLM provider: {last_error}")

    def generate(self, prompt: str) -> str:
        return self._call(prompt)

    def llm_generate(self, prompt: str) -> str:
        return self._call(prompt)
