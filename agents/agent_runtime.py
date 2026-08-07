import json
import os
import re
import threading
import time
from typing import Any

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - optional dependency
    load_dotenv = None

from memory import MemoryAgent


if load_dotenv is not None:
    load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "..", ".env"), override=False)
from validator import CodeValidationAgent
from response_validator import ResponseTypeAgent, ResponseValidationAgent
from llm_adapter import LocalLLMAdapter
from logging_utils import log_debug
from tool_config import AVAILABLE_TOOLS, TOOLS_SCHEMA


class AgentRuntime:
    def __init__(self, llm_adapter: LocalLLMAdapter, memory_agent: MemoryAgent):
        self.llm_adapter = llm_adapter
        self.memory_agent = memory_agent
        self.validator_agent = CodeValidationAgent(llm_adapter)
        self.response_validator_agent = ResponseValidationAgent(llm_adapter)
        self.response_type_agent = ResponseTypeAgent(llm_adapter)

    @staticmethod
    def _log_status(message: str) -> None:
        log_debug(message)

    @staticmethod
    def _show_processing_indicator(stop_event: threading.Event) -> None:
        enabled = os.getenv("AGENT_DEBUG_LOGS", "false").lower() in {"1", "true", "yes", "on"}
        if not enabled:
            return

        frames = ["Processing", "Processing.", "Processing..", "Processing..."]
        while not stop_event.is_set():
            for frame in frames:
                if stop_event.is_set():
                    break
                print(f"\r{frame}", end="", flush=True)
                time.sleep(0.35)
        print("\r" + " " * 16 + "\r", end="", flush=True)

    @staticmethod
    def compress_code_payload(results: list[dict]) -> str:
        if not isinstance(results, list):
            return json.dumps(results, ensure_ascii=False)

        cleaned_results = []
        for item in results:
            if "code" in item:
                code = item["code"]
                code = re.sub(r'^(import|package)\s+.*$', '', code, flags=re.MULTILINE)
                code = re.sub(r'//.*$', '', code, flags=re.MULTILINE)
                code = re.sub(r'\n\s*\n', '\n', code).strip()

                item_copy = item.copy()
                item_copy["code"] = code
                cleaned_results.append(item_copy)
            else:
                cleaned_results.append(item)

        return json.dumps(cleaned_results, ensure_ascii=False)

    def run_turn(self, messages: list[dict], max_turns: int | None = None, user_query: str | None = None):
        configured_turns = max_turns
        if configured_turns is None:
            configured_turns = int(os.getenv("AGENT_MAX_TURNS", "5"))

        turn = 0

        while turn < configured_turns:
            turn += 1

            stop_event = threading.Event()
            indicator_thread = threading.Thread(
                target=self._show_processing_indicator,
                args=(stop_event,),
                daemon=True,
            )
            indicator_thread.start()

            try:
                response = self.llm_adapter.complete(
                    messages=messages,
                    tools=TOOLS_SCHEMA,
                    tool_choice="auto",
                )
                stop_event.set()
                indicator_thread.join(timeout=0.2)
                print("\r" + " " * 16 + "\r", end="", flush=True)
            except Exception as exc:
                stop_event.set()
                indicator_thread.join(timeout=0.2)
                print("\r" + " " * 16 + "\r", end="", flush=True)
                self._log_status(f"[LLM] Request failed: {exc}")
                fallback_content = (
                    "The local language model is currently unavailable. "
                    "Please load a model in LM Studio or set LM_STUDIO_MODEL."
                )
                validated_content = self.validator_agent.validate_and_fix(fallback_content)
                if self.memory_agent and user_query:
                    self.memory_agent.update_memory(user_query, validated_content)
                messages.append({"role": "assistant", "content": validated_content})
                return validated_content

            response_msg = response.choices[0].message

            if response_msg.tool_calls:
                messages.append(response_msg)
                self._log_status(f"\n[LOOP - Turn {turn}] Agent requested tool calls. Processing...")
                for tool_call in response_msg.tool_calls:
                    func_name = tool_call.function.name
                    func_args = json.loads(tool_call.function.arguments)

                    self._log_status(f"\n[LOOP - Turn {turn}] Executing MCP Tool: '{func_name}'")
                    self._log_status(f"  Arguments: {func_args}")

                    if func_name in AVAILABLE_TOOLS:
                        raw_result = AVAILABLE_TOOLS[func_name](**func_args)
                        compressed_result = self.compress_code_payload(raw_result)

                        messages.append({
                            "tool_call_id": tool_call.id,
                            "role": "tool",
                            "name": func_name,
                            "content": compressed_result,
                        })
                    else:
                        self._log_status(f"Tool '{func_name}' is not available.")
            else:
                assistant_content = response_msg.content or ""
                expected_response_type = "direct_answer"
                if user_query:
                    expected_response_type = self.response_type_agent.classify_response_type(user_query)

                if expected_response_type == "code":
                    validated_content = self.validator_agent.validate_and_fix(assistant_content)
                else:
                    validated_content = assistant_content

                if user_query:
                    is_valid, validation_reason = self.response_validator_agent.validate_response(
                        user_query,
                        validated_content,
                        expected_response_type=expected_response_type,
                    )
                    if not is_valid:
                        self._log_status(f"[VALIDATION] Response was rejected: {validation_reason}")
                        messages.append({"role": "assistant", "content": validated_content})
                        messages.append({"role": "user", "content": f"Your previous answer was not sufficient. Please improve it. Reason: {validation_reason}"})
                        continue
                if self.memory_agent and user_query:
                    self.memory_agent.update_memory(user_query, validated_content)
                messages.append({"role": "assistant", "content": validated_content})
                return validated_content

        raise RuntimeError("Maximum number of turns reached without completion.")
