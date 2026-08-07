import importlib.util
import os
import sys
from pathlib import Path
from typing import Any

from openai import OpenAI

project_root = Path(__file__).resolve().parent.parent
mcp_server_path = project_root / "mcp-server" / "server.py"


def _parse_simple_yaml(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values

    current_profile: str | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        if line.startswith((" ", "\t")):
            if current_profile is None or ":" not in stripped:
                continue
            key, value = stripped.split(":", 1)
            values[f"{current_profile}_{key.strip()}"] = value.strip().strip("\"'")
            continue

        if stripped.endswith(":") and not stripped.startswith("-"):
            current_profile = stripped[:-1]
            continue

        if ":" not in stripped:
            continue
        key, value = stripped.split(":", 1)
        values[key.strip()] = value.strip().strip("\"'")
    return values


def _parse_properties(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values

    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("!"):
            continue
        if "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip().strip("\"'")
    return values


def _resolve_value(value: str | None, default: str | None = None) -> str | None:
    if value is None:
        return default

    text = str(value).strip()
    if not text:
        return default

    pattern = __import__("re").compile(r"\$\{([^}:]+)(?::([^}]+))?\}")

    def replacer(match: Any) -> str:
        var_name = match.group(1)
        fallback = match.group(2)
        env_value = os.getenv(var_name)
        if env_value is not None and env_value != "":
            return env_value
        return fallback if fallback is not None else ""

    return pattern.sub(replacer, text) or default


def load_llm_config(config_path: str | Path | None = None, profile: str | None = None) -> dict[str, Any]:
    config_file = Path(config_path) if config_path else None
    if config_file is not None and not config_file.is_absolute():
        config_file = (Path.cwd() / config_file).resolve()

    search_paths = []
    if config_file is not None:
        search_paths.append(config_file)

    search_paths.extend([
        project_root / ".env",
        project_root / "settings.yaml",
        project_root / "settings.yml",
        project_root / "config.properties",
        project_root / "settings.properties",
        project_root / ".env.local",
    ])

    resolved_file = None
    raw_values: dict[str, str] = {}

    for candidate in search_paths:
        if not candidate.exists():
            continue
        resolved_file = candidate
        suffix = candidate.suffix.lower()
        if suffix in {".yaml", ".yml"}:
            raw_values.update(_parse_simple_yaml(candidate))
        elif suffix == ".properties":
            raw_values.update(_parse_properties(candidate))
        else:
            for line in candidate.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" not in line:
                    continue
                key, value = line.split("=", 1)
                raw_values[key.strip()] = value.strip().strip("\"'")
        break

    selected_profile = profile or os.getenv("LLM_PROFILE") or raw_values.get("LLM_PROFILE") or raw_values.get("llm_profile") or "default"
    profile_prefix = f"{selected_profile}_"

    def get_value(*keys: str, default: str | None = None) -> str | None:
        for key in keys:
            env_value = os.getenv(key)
            if env_value is not None and env_value != "":
                return _resolve_value(env_value)
        for key in keys:
            value = raw_values.get(key)
            if value:
                return _resolve_value(value)
        for key in keys:
            profile_value = raw_values.get(f"{profile_prefix}{key}")
            if profile_value:
                return _resolve_value(profile_value)
        return _resolve_value(default)

    config = {
        "provider": get_value("LLM_PROVIDER", "OPENAI_PROVIDER", "provider", default="lmstudio"),
        "model": get_value("LMSTUDIO_MODEL", "LLM_MODEL", "OPENAI_MODEL", "model", default="qwen"),
        "base_url": get_value("LMSTUDIO_BASE_URL", "OPENAI_BASE_URL", "LLM_BASE_URL", "base_url", default="http://localhost:1234/v1"),
        "api_key": get_value("LMSTUDIO_API_KEY", "OPENAI_API_KEY", "LLM_API_KEY", "api_key", default="lm-studio"),
        "temperature": float(get_value("LLM_TEMPERATURE", default="0.2") or "0.2"),
        "max_tokens": int(get_value("LLM_MAX_TOKENS", default="512") or "512"),
        "config_file": str(resolved_file) if resolved_file else None,
        "profile": selected_profile,
    }

    models_value = get_value("models")
    if models_value:
        config["models"] = [item.strip() for item in models_value.split(",") if item.strip()]
    else:
        config["models"] = [config["model"]]

    return config


def build_client(config: dict[str, Any]):
    provider = (config.get("provider") or "lmstudio").lower()
    base_url = config.get("base_url") or "http://localhost:1234/v1"
    api_key = config.get("api_key") or "lm-studio"

    if provider in {"openai", "openai-compatible", "custom"}:
        return OpenAI(api_key=api_key)

    return OpenAI(base_url=base_url, api_key=api_key)


def load_mcp_tools() -> dict[str, Any]:
    spec = importlib.util.spec_from_file_location("mcp_server_module", mcp_server_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load MCP server module")

    mcp_module = importlib.util.module_from_spec(spec)
    sys.modules["mcp_server_module"] = mcp_module
    spec.loader.exec_module(mcp_module)

    return {
        "list_repos": mcp_module.list_repos,
        "search_code": mcp_module.search_code,
        "search_dags": mcp_module.search_dags,
        "get_module_dependencies": mcp_module.get_module_dependencies,
        "get_file": mcp_module.get_file,
    }
