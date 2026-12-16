import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fjr.ai import PROVIDERS, _chat_limits, _request
from fjr.cli import _configure


class _Response:
    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return json.dumps({"choices": [{"message": {"content": "resposta"}}]}).encode()


class GroqProviderTests(unittest.TestCase):
    def test_groq_is_the_default_provider_and_uses_supported_model(self):
        self.assertEqual(next(iter(PROVIDERS)), "groq")
        self.assertEqual(PROVIDERS["groq"][0], "GROQ_API_KEY")
        self.assertEqual(PROVIDERS["groq"][2], "openai/gpt-oss-20b")
        self.assertEqual(PROVIDERS["groq"][1], "https://api.groq.com/openai/v1/chat/completions")

    def test_groq_request_uses_completion_token_field(self):
        with patch.dict(os.environ, {"GROQ_API_KEY": "example-key", "FJR_MAX_OUTPUT_TOKENS": "1200"}):
            with patch("fjr.ai.urllib.request.urlopen", return_value=_Response()) as urlopen:
                answer = _request("groq", "system", [{"role": "user", "content": "ola"}])
        request = urlopen.call_args.args[0]
        body = json.loads(request.data.decode())
        self.assertEqual(answer, "resposta")
        self.assertEqual(request.full_url, "https://api.groq.com/openai/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer example-key")
        self.assertEqual(body["max_completion_tokens"], 800)
        self.assertNotIn("max_tokens", body)

    def test_old_larger_env_limits_are_capped_for_groq_free_tier(self):
        with patch.dict(os.environ, {
            "FJR_HISTORY_MESSAGES": "12",
            "FJR_CONTEXT_TOKENS": "8000",
            "FJR_MAX_OUTPUT_TOKENS": "1200",
        }):
            self.assertEqual(_chat_limits("groq"), (8, 5500, 800))

    def test_config_editor_adds_new_groq_key_without_overwriting_existing_values(self):
        with tempfile.TemporaryDirectory(prefix="fjr-config-test-") as directory:
            config_dir = Path(directory)
            env_path = config_dir / ".env"
            env_path.write_text("XAI_API_KEY=keep-this\nFJR_HISTORY_MESSAGES=12\n", encoding="utf-8")
            with patch("fjr.cli.config.ensure_user_dirs"), \
                    patch("fjr.cli.config.config_dir", return_value=config_dir), \
                    patch("fjr.cli.config.env_file", return_value=env_path), \
                    patch("fjr.cli._editor", return_value=True):
                _configure()
            result = env_path.read_text(encoding="utf-8")
            self.assertIn("XAI_API_KEY=keep-this", result)
            self.assertIn("FJR_HISTORY_MESSAGES=12", result)
            self.assertIn("GROQ_API_KEY=", result)


if __name__ == "__main__":
    unittest.main()
