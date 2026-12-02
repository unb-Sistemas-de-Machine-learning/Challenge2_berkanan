
import unittest
from unittest.mock import patch

import llm_provider


class TestLLMProvider(unittest.TestCase):

    @patch.dict("os.environ", {
        "LLM_PROVIDER": "gemini",
        "GEMINI_API_KEY": "test-api-key",
        "LLM_MODEL": "gemini-test",
        "LLM_FALLBACK_ENABLED": "true",
        "LLM_FALLBACK_PROVIDER": "ollama",
        "LLM_FALLBACK_MODEL": "qwen-test",
    }, clear=True)
    @patch("llm_provider._gemini_generate")
    @patch("llm_provider._ollama_generate")
    def test_uses_gemini_when_primary_succeeds(
        self, ollama_generate, gemini_generate
    ):
        gemini_generate.return_value = ("Resposta Gemini", "gemini-test")

        result = llm_provider.generate_text("Teste")

        self.assertEqual(result.text, "Resposta Gemini")
        self.assertEqual(result.provider, "gemini")
        self.assertEqual(result.model, "gemini-test")
        self.assertEqual(result.attempts, 1)
        ollama_generate.assert_not_called()

    @patch.dict("os.environ", {
        "LLM_PROVIDER": "gemini",
        "GEMINI_API_KEY": "test-api-key",
        "LLM_MODEL": "gemini-test",
        "LLM_FALLBACK_ENABLED": "true",
        "LLM_FALLBACK_PROVIDER": "ollama",
        "LLM_FALLBACK_MODEL": "qwen-test",
    }, clear=True)
    @patch("llm_provider._gemini_generate")
    @patch("llm_provider._ollama_generate")
    def test_uses_ollama_when_gemini_quota_is_exhausted(
        self, ollama_generate, gemini_generate
    ):
        gemini_generate.side_effect = RuntimeError(
            "RESOURCE_EXHAUSTED: quota exceeded"
        )
        ollama_generate.return_value = ("Resposta Ollama", "qwen-test")

        result = llm_provider.generate_text("Teste")

        self.assertEqual(result.text, "Resposta Ollama")
        self.assertEqual(result.provider, "ollama")
        self.assertEqual(result.model, "qwen-test")
        self.assertEqual(result.attempts, 2)
        ollama_generate.assert_called_once()

    @patch.dict("os.environ", {
        "LLM_PROVIDER": "gemini",
        "GEMINI_API_KEY": "test-api-key",
        "LLM_MODEL": "gemini-test",
        "LLM_FALLBACK_ENABLED": "true",
        "LLM_FALLBACK_PROVIDER": "ollama",
        "LLM_FALLBACK_MODEL": "qwen-test",
    }, clear=True)
    @patch("llm_provider._gemini_generate")
    @patch("llm_provider._ollama_generate")
    def test_does_not_fallback_for_http_429_without_quota_evidence(
        self, ollama_generate, gemini_generate
    ):
        gemini_generate.side_effect = RuntimeError("HTTP 429: rate limit")

        with self.assertRaises(llm_provider.LLMProviderError) as context:
            llm_provider.generate_text("Teste")

        self.assertEqual(context.exception.attempts, 1)
        self.assertIn("sem confirmação de cota", str(context.exception))
        ollama_generate.assert_not_called()

    @patch.dict("os.environ", {
        "LLM_PROVIDER": "gemini",
        "GEMINI_API_KEY": "",
        "LLM_MODEL": "gemini-test",
        "LLM_FALLBACK_ENABLED": "true",
        "LLM_FALLBACK_PROVIDER": "ollama",
        "LLM_FALLBACK_MODEL": "qwen-test",
    }, clear=True)
    @patch("llm_provider._ollama_generate")
    def test_does_not_fallback_when_gemini_key_is_missing(
        self, ollama_generate
    ):
        with self.assertRaises(llm_provider.LLMProviderError) as context:
            llm_provider.generate_text("Teste")

        self.assertIn("GEMINI_API_KEY não configurada", str(context.exception))
        self.assertEqual(context.exception.attempts, 0)
        ollama_generate.assert_not_called()

    @patch.dict("os.environ", {
        "LLM_PROVIDER": "gemini",
        "GEMINI_API_KEY": "test-api-key",
        "LLM_MODEL": "gemini-test",
        "LLM_FALLBACK_ENABLED": "false",
        "LLM_FALLBACK_PROVIDER": "ollama",
        "LLM_FALLBACK_MODEL": "qwen-test",
    }, clear=True)
    @patch("llm_provider._gemini_generate")
    @patch("llm_provider._ollama_generate")
    def test_does_not_fallback_when_fallback_is_disabled(
        self, ollama_generate, gemini_generate
    ):
        gemini_generate.side_effect = RuntimeError("quota exceeded")

        with self.assertRaises(llm_provider.LLMProviderError) as context:
            llm_provider.generate_text("Teste")

        self.assertIn("fallback Ollama desabilitado", str(context.exception))
        self.assertEqual(context.exception.attempts, 1)
        ollama_generate.assert_not_called()

    @patch.dict("os.environ", {
        "LLM_PROVIDER": "gemini",
        "GEMINI_API_KEY": "test-api-key",
        "LLM_MODEL": "gemini-test",
        "LLM_FALLBACK_ENABLED": "true",
        "LLM_FALLBACK_PROVIDER": "ollama",
        "LLM_FALLBACK_MODEL": "qwen-test",
    }, clear=True)
    @patch("llm_provider._gemini_generate")
    @patch("llm_provider._ollama_generate")
    def test_reports_error_when_ollama_is_unavailable(
        self, ollama_generate, gemini_generate
    ):
        gemini_generate.side_effect = RuntimeError("quota exceeded")
        ollama_generate.side_effect = RuntimeError("connection refused")

        with self.assertRaises(llm_provider.LLMProviderError) as context:
            llm_provider.generate_text("Teste")

        self.assertIn("Ollama indisponível", str(context.exception))
        self.assertEqual(context.exception.attempts, 2)
        ollama_generate.assert_called_once()


if __name__ == "__main__":
    unittest.main()
