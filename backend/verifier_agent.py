import math
import os
from typing import Any, Dict, List

from llm_provider import generate_text, LLMProviderError
from state import AgentState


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
    """Verificador semântico Configuração C (LLM compartilhado)."""
    print("-> Verificador LLM (Config C) checando alucinações...")

    llm_calls = state.get("llm_calls", 0)
    llm_limit = _get_llm_call_limit()

    llm_providers_used = list(state.get("llm_providers_used", []))
    llm_models_used = list(state.get("llm_models_used", []))

    if llm_calls >= llm_limit:
        return {
            "verification_passed": False,
            "verification_errors": [
                (
                    f"Limite de chamadas ao LLM atingido ({llm_limit}); "
                    "verificação C ignorada."
                )
            ],
            "llm_calls": llm_calls,
            "llm_providers_used": llm_providers_used,
            "llm_models_used": llm_models_used,
        }

    prompt = f"""
Resposta gerada:
{state.get("draft_response")}

Fontes usadas:
{state.get("matched_sources")}

A resposta está 100% suportada pelas fontes?
Responda apenas 'SIM' ou 'NAO'.
"""

    try:
        llm_response = generate_text(prompt)

        llm_calls += llm_response.attempts
        llm_providers_used.append(llm_response.provider)
        llm_models_used.append(llm_response.model)

        normalized = llm_response.text.strip().upper()
        passed = normalized == "SIM"

        return {
            "verification_passed": passed,
            "verification_errors": (
                []
                if passed
                else [
                    (
                        "O verificador LLM reprovou a resposta: "
                        "esperava exatamente 'SIM'."
                        if normalized
                        else "O verificador LLM não retornou uma resposta válida."
                    )
                ]
            ),
            "llm_calls": llm_calls,
            "llm_providers_used": llm_providers_used,
            "llm_models_used": llm_models_used,
        }

    except LLMProviderError as exc:
        llm_calls += exc.attempts

        return {
            "verification_passed": False,
            "verification_errors": [
                f"Falha ao executar o verificador LLM: {exc}"
            ],
            "llm_calls": llm_calls,
            "llm_providers_used": llm_providers_used,
            "llm_models_used": llm_models_used,
        }

    except Exception as exc:
        return {
            "verification_passed": False,
            "verification_errors": [
                f"Falha ao processar resposta do verificador LLM: {exc}"
            ],
            "llm_calls": llm_calls,
            "llm_providers_used": llm_providers_used,
            "llm_models_used": llm_models_used,
        }
