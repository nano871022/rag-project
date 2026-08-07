import sys
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ingest.parse_repo as parse_repo


def test_analizar_con_agente_ia_success():
    # Mock LLM client and config
    mock_client = MagicMock()
    mock_config = {
        "provider": "lmstudio",
        "model": "qwen",
        "base_url": "http://localhost:1234/v1",
        "api_key": "lm-studio",
        "temperature": 0.2,
        "max_tokens": 512,
    }

    # Mock chat completion response
    mock_response = MagicMock()
    mock_message = MagicMock()
    mock_message.content = "```json\n{\"summary\": \"Este es un resumen del archivo.\", \"responsibility\": \"Clase de utilidad\"}\n```"
    mock_response.choices = [MagicMock(message=mock_message)]
    mock_client.chat.completions.create.return_value = mock_response

    with patch("ingest.parse_repo._get_llm_client_and_config", return_value=(mock_client, mock_config)):
        result = parse_repo.analizar_con_agente_ia("test-repo", "src/Main.java", "public class Main {}", True)

        # Verify that client was called with correct parameters
        mock_client.chat.completions.create.assert_called_once()
        args, kwargs = mock_client.chat.completions.create.call_args
        assert kwargs["model"] == "qwen"
        assert kwargs["temperature"] == 0.2
        assert kwargs["max_tokens"] == 512
        assert any("Main.java" in msg["content"] or "Main.java" in msg.get("content", "") for msg in kwargs["messages"])

        # Verify the returned json parses correctly and is un-markdowned
        assert result == {"summary": "Este es un resumen del archivo.", "responsibility": "Clase de utilidad"}


def test_analizar_con_agente_ia_fallback_on_error():
    # Mock LLM client to raise an exception
    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = Exception("Connection refused")
    mock_config = {"model": "qwen"}

    with patch("ingest.parse_repo._get_llm_client_and_config", return_value=(mock_client, mock_config)):
        result = parse_repo.analizar_con_agente_ia("test-repo", "src/Main.java", "public class Main {}", True)

        # It should fall back to the simulated response rather than crashing
        assert "Análisis simulado" in result["agent_analysis"]


def test_get_llm_client_and_config():
    # Verify that lazy loader configures itself correctly using project settings.yaml
    with patch("ingest.parse_repo.LLM_CONFIG_AVAILABLE", True), \
         patch("ingest.parse_repo.load_llm_config") as mock_load, \
         patch("ingest.parse_repo.build_client") as mock_build:

        # Reset global state for test repeatability
        parse_repo._llm_client = None
        parse_repo._llm_config = None

        mock_load.return_value = {"model": "qwen"}
        mock_build.return_value = "mocked_client"

        client, config = parse_repo._get_llm_client_and_config()

        assert client == "mocked_client"
        assert config == {"model": "qwen"}

        # Ensure it resolves settings.yaml
        mock_load.assert_called_once()
        args, _ = mock_load.call_args
        assert "settings.yaml" in str(args[0])
