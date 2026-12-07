
import logging
import math
import os
from typing import Any, Dict, List

from state import AgentState

logger = logging.getLogger(__name__)

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None
    types = None


MIN_GEMINI_TIMEOUT_MS = 10000
DEFAULT_GEMINI_TIMEOUT_MS = 15000


def _get_gemini_timeout_ms() -> int:
    try:
        timeout_ms = int(os.getenv("LLM_TIMEOUT_MS", str(DEFAULT_GEMINI_TIMEOUT_MS)))
    except (TypeError, ValueError):
        timeout_ms = DEFAULT_GEMINI_TIMEOUT_MS
    return max(timeout_ms, MIN_GEMINI_TIMEOUT_MS)


def _gemini_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or api_key.startswith("replace_with"):
        return None

    model_name = os.getenv("LLM_MODEL", "").strip()
    if not model_name or model_name == "not_configured":
        return None

    if genai is None:
        return None

    try:
        http_options = (
            types.HttpOptions(timeout=_get_gemini_timeout_ms()) if types is not None else None
        )
        if http_options is None:
            return genai.Client(api_key=api_key)
        return genai.Client(api_key=api_key, http_options=http_options)
    except Exception:
        return None


def _is_valid_api_key(value: str | None) -> bool:
    cleaned = (value or "").strip()
    return bool(cleaned and not cleaned.startswith(("replace_with", "CHANGE_ME")))


def _fallback_gemini_client() -> tuple[Any, str] | tuple[None, None]:
    primary_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    fallback_key = (os.getenv("FALLBACK_API_KEY") or "").strip()
    primary_model = os.getenv("LLM_MODEL", "").strip()
    fallback_model = os.getenv("LLM_FALLBACK_MODEL", "").strip()

    if not fallback_model or fallback_model == "not_configured":
        fallback_model = primary_model

    if not _is_valid_api_key(fallback_key) or not fallback_model or fallback_model == "not_configured":
        return None, None

    if fallback_key == primary_key and fallback_model == primary_model:
        return None, None

    if genai is None:
        return None, None

    try:
        http_options = (
            types.HttpOptions(timeout=_get_gemini_timeout_ms()) if types is not None else None
        )
        if http_options is None:
            return genai.Client(api_key=fallback_key), fallback_model
        return genai.Client(api_key=fallback_key, http_options=http_options), fallback_model
    except Exception as exc:
        logger.warning("Gemini fallback indisponível no verificador: %s", exc)
        return None, None


def _get_llm_call_limit() -> int:
    try:
        limit = int(os.getenv("MAX_LLM_CALLS_PER_RESPONSE", "2"))
    except (TypeError, ValueError):
        limit = 2
    return max(limit, 0)


# Expressões que identificam explicitamente insuficiência de evidências.
# A lista deve ser ampliada conforme os contratos de resposta evoluírem.
INSUFFICIENT_EVIDENCE_MARKERS = (
    "não foi possível realizar a comparação",
    "não existem nutrientes em comum",
    "não há evidência suficiente",
    "não foi possível verificar",
    "dados insuficientes",
)


def _validate_response(state: AgentState) -> List[str]:
    """Verifica se existe uma resposta textual válida."""
    response = state.get("draft_response")

    if not isinstance(response, str) or not response.strip():
        return ["V01: Resposta ausente ou vazia."]

    return []


def _validate_sources(state: AgentState) -> List[str]:
    """
    Verifica a estrutura das fontes recuperadas.

    Não comprova a veracidade semântica do conteúdo das fontes.
    """
    sources = state.get("matched_sources")

    if not isinstance(sources, list):
        return ["V03: Lista de fontes possui formato inválido."]

    if not sources:
        return ["V02: Resposta sem fontes documentais."]

    errors = []

    for index, source in enumerate(sources):
        if not isinstance(source, dict):
            errors.append(
                f"V03: Fonte {index + 1} possui formato inválido."
            )
            continue

        if not isinstance(source.get("text"), str) or not source["text"].strip():
            errors.append(
                f"V03: Fonte {index + 1} não possui texto válido."
            )

        if not isinstance(source.get("source"), str) or not source["source"].strip():
            errors.append(
                f"V03: Fonte {index + 1} não possui identificação."
            )

        similarity = source.get("similarity")

        if (
            not isinstance(similarity, (int, float))
            or isinstance(similarity, bool)
            or not math.isfinite(similarity)
            or not 0 <= similarity <= 1
        ):
            errors.append(
                f"V03: Similaridade da fonte {index + 1} é inválida."
            )

    return errors


def _is_explicitly_inconclusive(state: AgentState) -> bool:
    """
    Identifica respostas que declaram explicitamente
    insuficiência de evidências.

    A classificação sozinha não é suficiente: o texto também
    precisa comunicar a limitação ao usuário.
    """
    classification = state.get("classification_tone")
    response = state.get("draft_response")

    if classification != "INCONCLUSIVO":
        return False

    if not isinstance(response, str):
        return False

    normalized_response = response.casefold()

    return any(
        marker in normalized_response
        for marker in INSUFFICIENT_EVIDENCE_MARKERS
    )


def verifier_agent_node(state: AgentState) -> Dict[str, Any]:
    """
    Verificador determinístico - configuração B.

    Verifica presença da resposta, necessidade e estrutura
    das fontes documentais.

    Não utiliza LLM e não realiza validação semântica
    das afirmações.
    """
    print("-> Verificador determinístico avaliando resposta...")

    errors = _validate_response(state)

    if not errors:
        if _is_explicitly_inconclusive(state):
            # Uma resposta que declara insuficiência de evidências
            # pode ser válida mesmo sem fontes recuperadas.
            print("-> Verificador: insuficiência declarada.")
        else:
            errors.extend(_validate_sources(state))

    passed = not errors

    return {
        "verification_passed": passed,
        "verification_errors": errors
    }


def verifier_agent_llm_node(state: AgentState) -> Dict[str, Any]:
    """Verificador semântico Configuração C (LLM)."""
    print("-> Verificador LLM (Config C) checando alucinações...")

    llm_calls = state.get("llm_calls", 0)
    llm_limit = _get_llm_call_limit()

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or api_key.startswith("replace_with"):
        return {
            "verification_passed": False,
            "verification_errors": [
                "Configuração C indisponível: GEMINI_API_KEY não configurada."
            ],
            "llm_calls": llm_calls,
        }

    model_name = os.getenv("LLM_MODEL", "").strip()
    if not model_name or model_name == "not_configured":
        return {
            "verification_passed": False,
            "verification_errors": [
                "Configuração C indisponível: LLM_MODEL não configurada no ambiente."
            ],
            "llm_calls": llm_calls,
        }

    if llm_calls >= llm_limit:
        return {
            "verification_passed": False,
            "verification_errors": [
                f"Limite de chamadas ao LLM atingido ({llm_limit}); verificação C ignorada."
            ],
            "llm_calls": llm_calls,
        }

    client = _gemini_client()
    if client is None:
        return {
            "verification_passed": False,
            "verification_errors": [
                "Configuração C indisponível: cliente Gemini não pôde ser criado."
            ],
            "llm_calls": llm_calls,
        }

    try:
        prompt = f"""
Resposta gerada:
{state.get("draft_response")}

Fontes usadas:
{state.get("matched_sources")}

A resposta está 100% suportada pelas fontes?
Responda apenas 'SIM' ou 'NAO'.
"""
        llm_calls += 1
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
            )
        except Exception as primary_exc:
            fallback_client, fallback_model = _fallback_gemini_client()
            if fallback_client is None or not fallback_model:
                raise
            logger.warning(
                "Falha na chamada primária Gemini no verificador (%s); tentando fallback com modelo %s.",
                primary_exc,
                fallback_model,
            )
            response = fallback_client.models.generate_content(
                model=fallback_model,
                contents=prompt,
            )
        normalized = (response.text or "").strip().upper()
        passed = normalized == "SIM"
        return {
            "verification_passed": passed,
            "verification_errors": [] if passed else [
                (
                    "O verificador LLM reprovou a resposta: esperava exatamente 'SIM'."
                    if normalized
                    else "O verificador LLM não retornou uma resposta válida."
                )
            ],
            "llm_calls": llm_calls,
        }
    except Exception as exc:
        return {
            "verification_passed": False,
            "verification_errors": [
                f"Falha ao executar o verificador LLM: {exc}"
            ],
            "llm_calls": llm_calls,
        }
