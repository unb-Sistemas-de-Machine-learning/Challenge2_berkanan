
"""Camada compartilhada de provedores LLM.

Gemini é o provedor principal. Ollama só é utilizado quando
o Gemini retorna um erro identificável de esgotamento de cota.
"""

import json
import os
import urllib.error
import urllib.request

from dataclasses import dataclass
from typing import Any


@dataclass
class LLMResponse:
    text: str
    provider: str
    model: str
    attempts: int


class LLMProviderError(RuntimeError):
    """Erro controlado de execução dos provedores LLM."""

    def __init__(self, message: str, attempts: int = 0):
        super().__init__(message)
        self.attempts = attempts


def _gemini_generate(prompt: str) -> tuple[str, str]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model_name = os.getenv("LLM_MODEL", "").strip()

    if not api_key or api_key.startswith("replace_with"):
        raise LLMProviderError("GEMINI_API_KEY não configurada.")

    if not model_name or model_name == "not_configured":
        raise LLMProviderError("LLM_MODEL não configurado.")

    from google import genai
    from google.genai import types

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=8000),
    )

    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
    )

    text = (response.text or "").strip()
    if not text:
        raise RuntimeError("Gemini retornou uma resposta vazia.")

    return text, model_name


def _is_quota_exhausted(exc: Exception) -> bool:
    """Identifica esgotamento de cota sem tratar todo HTTP 429 como quota."""

    details = " ".join(
        str(value)
        for value in (
            exc,
            getattr(exc, "message", ""),
            getattr(exc, "status", ""),
            getattr(exc, "code", ""),
        )
        if value is not None
    ).lower()

    quota_markers = (
        "resource_exhausted",
        "quota exceeded",
        "quota has been exceeded",
        "exceeded your current quota",
        "quota limit",
        "daily quota",
        "per-day quota",
    )

    return any(marker in details for marker in quota_markers)


def _ollama_generate(prompt: str) -> tuple[str, str]:
    base_url = os.getenv(
        "OLLAMA_BASE_URL",
        "http://localhost:11434",
    ).rstrip("/")

    model_name = os.getenv("LLM_FALLBACK_MODEL", "").strip()

    if not model_name or model_name == "not_configured":
        raise RuntimeError("LLM_FALLBACK_MODEL do Ollama não configurado.")

    timeout = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "60"))

    payload = {
        "model": model_name,
        "messages": [
            {
                "role": "user",
                "content": prompt,
            }
        ],
        "stream": False,
        "options": {
            "temperature": 0,
            "num_predict": 256,
            "repeat_penalty": 1.15,
            "repeat_last_n": 64,
        },
    }

    request = urllib.request.Request(
        url=f"{base_url}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Ollama HTTP {exc.code}: {detail}"
        ) from exc

    text = (
        result.get("message", {}).get("content", "")
        if isinstance(result, dict)
        else ""
    )

    if not isinstance(text, str) or not text.strip():
        raise RuntimeError("Ollama retornou uma resposta vazia ou inválida.")

    return text.strip(), model_name


def generate_text(prompt: str) -> LLMResponse:
    """Gera texto usando Gemini e, exclusivamente por quota, Ollama."""

    primary_provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()

    if primary_provider != "gemini":
        raise LLMProviderError(
            f"Provedor principal não suportado: {primary_provider}."
        )

    try:
        text, model = _gemini_generate(prompt)
        return LLMResponse(
            text=text,
            provider="gemini",
            model=model,
            attempts=1,
        )

    except Exception as exc:
        if isinstance(exc, LLMProviderError):
            raise

        if not _is_quota_exhausted(exc):
            raise LLMProviderError(
                f"Falha no Gemini sem confirmação de cota esgotada: {exc}",
                attempts=1,
            ) from exc

        fallback_enabled = (
            os.getenv("LLM_FALLBACK_ENABLED", "false").strip().lower()
            == "true"
        )
        fallback_provider = (
            os.getenv("LLM_FALLBACK_PROVIDER", "ollama").strip().lower()
        )

        if not fallback_enabled or fallback_provider != "ollama":
            raise LLMProviderError(
                "Cota do Gemini esgotada; fallback Ollama desabilitado.",
                attempts=1,
            ) from exc

        try:
            text, model = _ollama_generate(prompt)

            return LLMResponse(
                text=text,
                provider="ollama",
                model=model,
                attempts=2,
            )

        except Exception as fallback_exc:
            raise LLMProviderError(
                f"Gemini sem cota e Ollama indisponível: {fallback_exc}",
                attempts=2,
            ) from fallback_exc
