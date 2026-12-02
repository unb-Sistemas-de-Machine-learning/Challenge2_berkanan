import os
import time
from unittest.mock import patch

os.environ["LLM_PROVIDER"] = "gemini"
os.environ["LLM_FALLBACK_ENABLED"] = "true"
os.environ["LLM_FALLBACK_PROVIDER"] = "ollama"
os.environ["LLM_FALLBACK_MODEL"] = "qwen2.5:3b"
os.environ["OLLAMA_BASE_URL"] = "http://host.docker.internal:11434"
os.environ["OLLAMA_TIMEOUT_SECONDS"] = "180"

from llm_provider import generate_text, _ollama_generate

prompt = (
    "Responda em português brasileiro: "
    "explique o que é sódio nos alimentos."
)

print("TIMEOUT CONFIGURADO:", os.getenv("OLLAMA_TIMEOUT_SECONDS"))
print("MODELO CONFIGURADO:", os.getenv("LLM_FALLBACK_MODEL"))

try:
    print("\n--- TESTE DIRETO DO OLLAMA ---")
    inicio = time.monotonic()
    texto, modelo = _ollama_generate(prompt)
    print("TEMPO:", round(time.monotonic() - inicio, 2), "segundos")
    print("MODELO:", modelo)
    print("RESPOSTA:", texto)

    print("\n--- TESTE DO FALLBACK COMPLETO ---")
    inicio = time.monotonic()

    with patch(
        "llm_provider._gemini_generate",
        side_effect=RuntimeError("RESOURCE_EXHAUSTED: quota exceeded"),
    ):
        result = generate_text(prompt)

    print("TEMPO:", round(time.monotonic() - inicio, 2), "segundos")
    print("PROVEDOR:", result.provider)
    print("MODELO:", result.model)
    print("TENTATIVAS:", result.attempts)
    print("RESPOSTA:", result.text)

except Exception as exc:
    print("\nERRO:", type(exc).__name__)
    print("DETALHE:", repr(exc))