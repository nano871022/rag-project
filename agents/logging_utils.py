import os


def is_debug_logging_enabled() -> bool:
    return os.getenv("AGENT_DEBUG_LOGS", "false").lower() in {"1", "true", "yes", "on"}


def log_debug(message: str) -> None:
    if is_debug_logging_enabled():
        print(message)
