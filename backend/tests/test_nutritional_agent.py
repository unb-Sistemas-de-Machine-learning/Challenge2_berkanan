import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from nutritional_agent import (
    AVISO_SAUDAVEL,
    _deterministic_classification,
    _deterministic_nutrition_analysis,
    _get_fallback_gemini_client,
    nutritional_agent_node,
)
from rotulagem import LIMITES_RESERVA, classificar_alto_em


class TestNutritionalAgentDeterministicTone(unittest.TestCase):
    def test_high_sugar_is_always_evitar(self):
        dados = {
            "acucares_adicionados_g": 20,
            "gorduras_saturadas_g": 7,
            "sodio_mg": 700,
        }
        classificacao = classificar_alto_em(
            {
                "acucares_adicionados": 20,
                "gorduras_saturadas": 7,
                "sodio": 700,
            },
            "solido",
            LIMITES_RESERVA,
        )

        self.assertEqual(
            _deterministic_classification(dados, classificacao),
            "EVITAR",
        )

    def test_missing_product_values_are_inconclusive(self):
        dados = {}
        classificacao = classificar_alto_em(
            {
                "acucares_adicionados": None,
                "gorduras_saturadas": None,
                "sodio": None,
            },
            "solido",
            LIMITES_RESERVA,
        )

        self.assertEqual(
            _deterministic_classification(dados, classificacao),
            "INCONCLUSIVO",
        )

    @patch("nutritional_agent._get_gemini_model", return_value=None)
    @patch(
        "nutritional_agent.query_knowledge_base",
        return_value=[
            {
                "text": "Limite literal da IN 75.",
                "source": "in_75_2020_dou.html",
                "similarity": 0.9,
                "source_title": "IN 75/2020",
            }
        ],
    )
    def test_llm_failure_preserves_evitar(
        self,
        _query_knowledge_base,
        _get_gemini_model,
    ):
        state = {
            "text_query": "Analise o produto",
            "extracted_ocr_data": {
                "tipo_alimento": "solido",
                "acucares_adicionados_g": 20,
                "gorduras_saturadas_g": 7,
                "sodio_mg": 700,
            },
            "user_profile": {
                "has_diabetes": True,
                "has_hypertension": True,
            },
            "llm_calls": 0,
        }

        result = nutritional_agent_node(state)

        self.assertEqual(result["classification_tone"], "EVITAR")
        self.assertEqual(result["llm_calls"], 0)

    @patch("nutritional_agent.database.get_taco_alimento", return_value=[])
    @patch("nutritional_agent.database.get_limites_rotulagem")
    @patch("nutritional_agent._get_gemini_model", return_value=None)
    @patch("nutritional_agent.query_knowledge_base", return_value=[
        {"text": "Fonte oficial.", "source": "in_75.pdf", "similarity": 0.9}
    ])
    def test_database_available_uses_postgres_limits(
        self,
        _query,
        _model,
        get_limits,
        get_taco,
    ):
        get_limits.return_value = [
            {
                "categoria": "sólido",
                "nutriente": "açúcares adicionados",
                "limite_100g": 15,
                "unidade": "g",
                "trecho_norma": "Limite sólido.",
            },
            {
                "categoria": "líquido",
                "nutriente": "açúcares adicionados",
                "limite_100g": 7.5,
                "unidade": "g",
                "trecho_norma": "Limite líquido.",
            },
            {
                "categoria": "sólido",
                "nutriente": "gorduras saturadas",
                "limite_100g": 6,
                "unidade": "g",
                "trecho_norma": "Limite gorduras.",
            },
            {
                "categoria": "líquido",
                "nutriente": "gorduras saturadas",
                "limite_100g": 3,
                "unidade": "g",
                "trecho_norma": "Limite gorduras líquido.",
            },
            {
                "categoria": "sólido",
                "nutriente": "sódio",
                "limite_100g": 600,
                "unidade": "mg",
                "trecho_norma": "Limite sódio.",
            },
            {
                "categoria": "líquido",
                "nutriente": "sódio",
                "limite_100g": 300,
                "unidade": "mg",
                "trecho_norma": "Limite sódio líquido.",
            },
        ]
        state = {
            "text_query": "Analise",
            "extracted_ocr_data": {"tipo_alimento": "solido", "sodio_mg": 700},
            "llm_calls": 0,
        }

        result = nutritional_agent_node(state)

        get_limits.assert_called_once_with()
        get_taco.assert_not_called()
        self.assertEqual(result["classification_tone"], "EVITAR")

    @patch("nutritional_agent.database.get_taco_alimento")
    @patch("nutritional_agent.database.get_limites_rotulagem", return_value=[])
    @patch("nutritional_agent._get_gemini_model", return_value=None)
    @patch("nutritional_agent.query_knowledge_base", return_value=[
        {"text": "Fonte oficial.", "source": "in_75.pdf", "similarity": 0.9}
    ])
    def test_database_unavailable_uses_reserve_and_warning(
        self,
        _query,
        _model,
        get_limits,
        get_taco,
    ):
        state = {
            "text_query": "Analise",
            "extracted_ocr_data": {
                "acucares_adicionados_g": 20,
                "gorduras_saturadas_g": 7,
                "sodio_mg": 700,
                "tipo_alimento": "solido",
            },
            "llm_calls": 0,
        }

        with patch("nutritional_agent.logger.warning") as warning:
            result = nutritional_agent_node(state)

        get_limits.assert_called_once_with()
        get_taco.assert_not_called()
        self.assertEqual(result["classification_tone"], "EVITAR")
        warning.assert_any_call(
            "limites da reserva em código, banco indisponível"
        )

    @patch("nutritional_agent.database.get_taco_alimento")
    @patch(
        "nutritional_agent.database.get_limites_rotulagem",
        side_effect=Exception("db fora"),
    )
    @patch("nutritional_agent._get_gemini_model", return_value=None)
    @patch("nutritional_agent.query_knowledge_base", return_value=[
        {"text": "Fonte oficial.", "source": "in_75.pdf", "similarity": 0.9}
    ])
    def test_database_exception_uses_reserve_and_warning(
        self,
        _query,
        _model,
        get_limits,
        get_taco,
    ):
        state = {
            "text_query": "Analise",
            "extracted_ocr_data": {
                "acucares_adicionados_g": 20,
                "gorduras_saturadas_g": 7,
                "sodio_mg": 700,
                "tipo_alimento": "solido",
            },
            "llm_calls": 0,
        }

        result = nutritional_agent_node(state)

        get_limits.assert_called_once_with()
        get_taco.assert_not_called()
        self.assertEqual(result["classification_tone"], "EVITAR")
        self.assertTrue(any(
            "reserva" in warning.lower() and "banco" in warning.lower()
            for warning in result["warnings"]
        ))

    @patch("nutritional_agent.database.get_taco_alimento")
    @patch("nutritional_agent.database.get_limites_rotulagem", return_value=[])
    @patch("nutritional_agent._get_gemini_model", return_value=None)
    @patch("nutritional_agent.query_knowledge_base", return_value=[
        {"text": "Fonte oficial.", "source": "in_75.pdf", "similarity": 0.9}
    ])
    def test_taco_is_not_queried_by_product_name(
        self,
        _query,
        _model,
        _get_limits,
        get_taco,
    ):
        state = {
            "text_query": "Analise",
            "extracted_ocr_data": {
                "product_name": "Produto qualquer",
            },
            "llm_calls": 0,
        }

        nutritional_agent_node(state)

        get_taco.assert_not_called()

    @patch("nutritional_agent.database.get_taco_alimento", return_value=[])
    @patch("nutritional_agent.database.get_limites_rotulagem", return_value=[])
    @patch("nutritional_agent._get_gemini_model", return_value=None)
    @patch("nutritional_agent.query_knowledge_base", return_value=[
        {"text": "Fonte oficial.", "source": "in_75.pdf", "similarity": 0.9}
    ])
    def test_saudavel_includes_fixed_warning(
        self,
        _query,
        _model,
        _get_limits,
        _get_taco,
    ):
        result = nutritional_agent_node({
            "extracted_ocr_data": {
                "tipo_alimento": "solido",
                "acucares_adicionados_g": 0,
                "gorduras_saturadas_g": 0,
                "sodio_mg": 0,
                "alergicos_contem": "",
                "alergicos_pode_conter": "",
            },
            "llm_calls": 0,
        })

        self.assertEqual(result["classification_tone"], "SAUDAVEL")
        self.assertIn(AVISO_SAUDAVEL, result["warnings"])

    @patch("nutritional_agent.database.get_taco_alimento", return_value=[])
    @patch("nutritional_agent.database.get_limites_rotulagem", return_value=[])
    @patch("nutritional_agent._get_gemini_model", return_value=None)
    @patch("nutritional_agent.query_knowledge_base", return_value=[
        {"text": "Fonte oficial.", "source": "in_75.pdf", "similarity": 0.9}
    ])
    def test_non_saudavel_has_no_fixed_warning(
        self,
        _query,
        _model,
        _get_limits,
        _get_taco,
    ):
        result = nutritional_agent_node({
            "extracted_ocr_data": {
                "tipo_alimento": "solido",
                "acucares_adicionados_g": 20,
                "gorduras_saturadas_g": 0,
                "sodio_mg": 0,
                "alergicos_contem": "",
                "alergicos_pode_conter": "",
            },
            "llm_calls": 0,
        })

        self.assertEqual(result["classification_tone"], "EVITAR")
        self.assertNotIn(AVISO_SAUDAVEL, result["warnings"])

    @patch("nutritional_agent.database.get_taco_alimento", return_value=[])
    @patch("nutritional_agent.database.get_limites_rotulagem", return_value=[])
    @patch("nutritional_agent._get_gemini_model", return_value=None)
    @patch("nutritional_agent.query_knowledge_base", return_value=[])
    def test_missing_tipo_is_inconclusive(
        self,
        _query,
        _model,
        _get_limits,
        _get_taco,
    ):
        result = nutritional_agent_node({
            "extracted_ocr_data": {
                "acucares_adicionados_g": 10,
            },
            "llm_calls": 0,
        })

        self.assertEqual(result["classification_tone"], "INCONCLUSIVO")
        self.assertIn(
            "Tipo do produto (sólido ou líquido) não informado; "
            "confirme o tipo antes da análise.",
            result["warnings"],
        )
        self.assertIn("confirmação", result["draft_response"].lower())

    @patch("nutritional_agent.database.get_taco_alimento", return_value=[])
    @patch("nutritional_agent.database.get_limites_rotulagem", return_value=[])
    @patch("nutritional_agent._get_gemini_model", return_value=None)
    @patch("nutritional_agent.query_knowledge_base", return_value=[])
    def test_missing_tipo_declares_insufficient_evidence(
        self,
        _query,
        _model,
        _get_limits,
        _get_taco,
    ):
        result = nutritional_agent_node({
            "extracted_ocr_data": {"acucares_adicionados_g": 10},
            "llm_calls": 0,
        })

        self.assertIn(
            "não há evidência suficiente",
            result["draft_response"].lower(),
        )

    @patch("nutritional_agent.database.get_limites_rotulagem", return_value=[])
    @patch("nutritional_agent._get_gemini_model", return_value=None)
    @patch(
        "nutritional_agent.query_knowledge_base",
        return_value=[
            {
                "text": "Orientação oficial.",
                "source": "guia_alimentar.pdf",
                "similarity": 0.9,
            }
        ],
    )
    @patch("nutritional_agent.socket.create_connection")
    def test_qa_without_product_queries_rag(
        self,
        _create_connection,
        query_knowledge_base,
        _get_gemini_model,
        _get_limits,
    ):
        result = nutritional_agent_node({
            "request_type": "qa",
            "text_query": "O que recomenda o Guia Alimentar?",
            "extracted_ocr_data": {},
            "llm_calls": 0,
        })

        query_knowledge_base.assert_called_once()
        self.assertTrue(result["matched_sources"])

    def test_qa_without_product_prompt_omits_confirmar_tipo(self):
        prompts = []
        model = SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda **kwargs: (
                    prompts.append(kwargs["contents"])
                    or SimpleNamespace(
                        text=(
                            '{"draft_response":"Resposta baseada na fonte.",'
                            '"classification_tone":"INCONCLUSIVO","warnings":[]}'
                        )
                    )
                )
            )
        )

        with (
            patch("nutritional_agent.database.get_limites_rotulagem", return_value=[]),
            patch("nutritional_agent.database.get_taco_alimento", return_value=[]),
            patch("nutritional_agent._get_gemini_model", return_value=model),
            patch(
                "nutritional_agent.query_knowledge_base",
                return_value=[
                    {
                        "text": "Orientação oficial.",
                        "source": "guia_alimentar.pdf",
                        "similarity": 0.9,
                    }
                ],
            ),
            patch("nutritional_agent.socket.create_connection"),
        ):
            nutritional_agent_node({
                "request_type": "qa",
                "text_query": "O que recomenda o Guia Alimentar?",
                "extracted_ocr_data": {},
                "llm_calls": 0,
            })

        self.assertEqual(len(prompts), 1)
        self.assertNotIn("confirmar_tipo", prompts[0])

    @patch("nutritional_agent.database.get_limites_rotulagem", return_value=[])
    @patch("nutritional_agent._get_gemini_model", return_value=None)
    @patch(
        "nutritional_agent.query_knowledge_base",
        return_value=[
            {
                "text": "Orientação oficial.",
                "source": "guia_alimentar.pdf",
                "similarity": 0.9,
            }
        ],
    )
    @patch("nutritional_agent.socket.create_connection")
    def test_qa_without_product_has_no_allergen_warning(
        self,
        _create_connection,
        _query_knowledge_base,
        _get_gemini_model,
        _get_limits,
    ):
        result = nutritional_agent_node({
            "request_type": "qa",
            "text_query": "O que recomenda o Guia Alimentar?",
            "llm_calls": 0,
        })

        self.assertFalse(any("ALÉRGICOS" in warning for warning in result["warnings"]))

    @patch("nutritional_agent.database.get_limites_rotulagem", return_value=[])
    @patch("nutritional_agent._get_gemini_model", return_value=None)
    @patch("nutritional_agent.query_knowledge_base", return_value=[])
    @patch("nutritional_agent.socket.create_connection")
    def test_qa_without_product_and_sources_declares_insufficient_evidence(
        self,
        _create_connection,
        _query_knowledge_base,
        _get_gemini_model,
        _get_limits,
    ):
        result = nutritional_agent_node({
            "request_type": "qa",
            "text_query": "Pergunta sem cobertura.",
            "extracted_ocr_data": None,
            "llm_calls": 0,
        })

        self.assertEqual(result["classification_tone"], "INCONCLUSIVO")
        self.assertIn(
            "não há evidência suficiente",
            result["draft_response"].lower(),
        )

    @patch("nutritional_agent.query_knowledge_base")
    def test_ocr_analysis_without_tipo_still_requires_tipo(
        self,
        query_knowledge_base,
    ):
        result = nutritional_agent_node({
            "request_type": "ocr_analysis",
            "extracted_ocr_data": {"acucares_adicionados_g": 10},
            "llm_calls": 0,
        })

        query_knowledge_base.assert_not_called()
        self.assertEqual(result["classification_tone"], "INCONCLUSIVO")
        self.assertIn(
            "Tipo do produto (sólido ou líquido) não informado; "
            "confirme o tipo antes da análise.",
            result["warnings"],
        )

    @patch("nutritional_agent.database.get_taco_alimento", return_value=[])
    @patch("nutritional_agent.database.get_limites_rotulagem", return_value=[])
    @patch("nutritional_agent._get_gemini_model", return_value=None)
    @patch("nutritional_agent.query_knowledge_base", return_value=[
        {"text": "Fonte oficial.", "source": "in_75.pdf", "similarity": 0.9}
    ])
    def test_liquid_type_high_sugar_is_evitar(
        self,
        _query,
        _model,
        _get_limits,
        _get_taco,
    ):
        result = nutritional_agent_node({
            "extracted_ocr_data": {
                "tipo_alimento": "liquido",
                "acucares_adicionados_g": 10,
            },
            "llm_calls": 0,
        })

        self.assertEqual(result["classification_tone"], "EVITAR")

    @patch("nutritional_agent.database.get_taco_alimento", return_value=[])
    @patch("nutritional_agent.database.get_limites_rotulagem", return_value=[])
    @patch("nutritional_agent._get_gemini_model")
    @patch("nutritional_agent.query_knowledge_base", return_value=[
        {"text": "Fonte oficial.", "source": "in_75.pdf", "similarity": 0.9}
    ])
    def test_inconclusive_tone_wins_over_gemini(
        self,
        _query,
        get_model,
        _get_limits,
        _get_taco,
    ):
        get_model.return_value = SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda **kwargs: SimpleNamespace(
                    text=(
                        '{"draft_response":"Sugestao",'
                        '"classification_tone":"EVITAR","warnings":[]}'
                    )
                )
            )
        )

        result = nutritional_agent_node({
            "extracted_ocr_data": {
                "tipo_alimento": "solido",
            },
            "llm_calls": 0,
        })

        self.assertEqual(result["classification_tone"], "INCONCLUSIVO")

    @patch("nutritional_agent.database.get_taco_alimento", return_value=[])
    @patch("nutritional_agent.database.get_limites_rotulagem", return_value=[])
    @patch("nutritional_agent._get_gemini_model", return_value=None)
    @patch("nutritional_agent.query_knowledge_base", return_value=[
        {"text": "Fonte oficial.", "source": "in_75.pdf", "similarity": 0.9}
    ])
    def test_missing_allergens_add_warning(
        self,
        _query,
        _model,
        _get_limits,
        _get_taco,
    ):
        result = nutritional_agent_node({
            "extracted_ocr_data": {
                "tipo_alimento": "solido",
                "acucares_adicionados_g": 5,
            },
            "llm_calls": 0,
        })

        self.assertIn(
            "Não foi possível ler a linha ALÉRGICOS; confira a embalagem.",
            result["warnings"],
        )

    @patch("nutritional_agent.database.get_taco_alimento", return_value=[])
    @patch("nutritional_agent.database.get_limites_rotulagem", return_value=[])
    @patch("nutritional_agent._get_gemini_model", return_value=None)
    @patch("nutritional_agent.query_knowledge_base", return_value=[
        {"text": "Fonte oficial.", "source": "in_75.pdf", "similarity": 0.9}
    ])
    def test_allergen_warning_is_for_user_and_no_internal_instruction(
        self,
        _query,
        _model,
        _get_limits,
        _get_taco,
    ):
        result = nutritional_agent_node({
            "extracted_ocr_data": {
                "tipo_alimento": "solido",
                "acucares_adicionados_g": 5,
                "alergicos_contem": "leite",
                "alergicos_pode_conter": "soja",
            },
            "llm_calls": 0,
        })

        self.assertTrue(any(
            "Pode conter: soja. Confira sempre a embalagem." == warning
            for warning in result["warnings"]
        ))
        self.assertFalse(any(
            "Não afirmar" in warning
            for warning in result["warnings"]
        ))

    def test_gemini_timeout_enforces_minimum_10s_deadline(self):
        import os
        import nutritional_agent

        with patch.dict("os.environ", {}, clear=False):
            os.environ.pop("LLM_TIMEOUT_MS", None)
            self.assertEqual(nutritional_agent._get_gemini_timeout_ms(), 15000)

        with patch.dict("os.environ", {"LLM_TIMEOUT_MS": "8000"}):
            self.assertEqual(nutritional_agent._get_gemini_timeout_ms(), 10000)

        with patch.dict("os.environ", {"LLM_TIMEOUT_MS": "20000"}):
            self.assertEqual(nutritional_agent._get_gemini_timeout_ms(), 20000)

    @patch("nutritional_agent.database.get_taco_alimento", return_value=[])
    @patch("nutritional_agent.database.get_limites_rotulagem", return_value=[])
    @patch("nutritional_agent._get_gemini_model", return_value=None)
    @patch("nutritional_agent.query_knowledge_base")
    def test_llm_puro_does_not_query_rag(
        self,
        query_knowledge_base,
        _get_gemini_model,
        _get_limits,
        _get_taco,
    ):
        nutritional_agent_node({
            "request_type": "qa",
            "modo_execucao": "llm_puro",
            "text_query": "Pergunta para o benchmark.",
            "extracted_ocr_data": {},
            "llm_calls": 0,
        })

        query_knowledge_base.assert_not_called()

    def test_llm_puro_prompt_has_no_sources(self):
        prompts = []
        model = SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda **kwargs: (
                    prompts.append(kwargs["contents"])
                    or SimpleNamespace(
                        text=(
                            '{"draft_response":"Resposta sem fontes.",'
                            '"classification_tone":"INCONCLUSIVO","warnings":[]}'
                        )
                    )
                )
            )
        )

        with (
            patch("nutritional_agent.database.get_limites_rotulagem", return_value=[]),
            patch("nutritional_agent.database.get_taco_alimento", return_value=[]),
            patch("nutritional_agent._get_gemini_model", return_value=model),
            patch(
                "nutritional_agent.query_knowledge_base",
                return_value=[{"text": "Fonte oficial simulada."}],
            ),
        ):
            result = nutritional_agent_node({
                "request_type": "qa",
                "modo_execucao": "llm_puro",
                "text_query": "Pergunta para o benchmark.",
                "extracted_ocr_data": {},
                "llm_calls": 0,
            })

        self.assertEqual(len(prompts), 1)
        self.assertNotIn("Fonte oficial simulada.", prompts[0])
        self.assertEqual(result["matched_sources"], [])

    def _model_capturing_prompt(self, prompts):
        return SimpleNamespace(
            models=SimpleNamespace(
                generate_content=lambda **kwargs: (
                    prompts.append(kwargs["contents"])
                    or SimpleNamespace(
                        text=(
                            '{"draft_response":"Resposta simulada.",'
                            '"classification_tone":"INCONCLUSIVO","warnings":[]}'
                        )
                    )
                )
            )
        )

    def test_prompt_includes_user_question_in_rag(self):
        prompts = []
        model = self._model_capturing_prompt(prompts)

        with (
            patch("nutritional_agent.database.get_limites_rotulagem", return_value=[]),
            patch("nutritional_agent.database.get_taco_alimento", return_value=[]),
            patch("nutritional_agent._get_gemini_model", return_value=model),
            patch(
                "nutritional_agent.query_knowledge_base",
                return_value=[{
                    "text": "Trecho do Guia Alimentar.",
                    "source_title": "Guia Alimentar",
                }],
            ),
            patch("nutritional_agent.socket.create_connection"),
        ):
            nutritional_agent_node({
                "request_type": "qa",
                "text_query": "O que é o Guia Alimentar?",
                "extracted_ocr_data": {},
                "llm_calls": 0,
            })

        self.assertIn("O que é o Guia Alimentar?", prompts[0])
        self.assertIn("Contexto oficial recuperado", prompts[0])

    def test_llm_puro_prompt_has_question_without_context(self):
        prompts = []
        model = self._model_capturing_prompt(prompts)

        with (
            patch("nutritional_agent.database.get_limites_rotulagem", return_value=[]),
            patch("nutritional_agent.database.get_taco_alimento", return_value=[]),
            patch("nutritional_agent._get_gemini_model", return_value=model),
            patch("nutritional_agent.query_knowledge_base") as query_knowledge_base,
        ):
            nutritional_agent_node({
                "request_type": "qa",
                "modo_execucao": "llm_puro",
                "text_query": "O que é o Guia Alimentar?",
                "extracted_ocr_data": {},
                "llm_calls": 0,
            })

        self.assertIn("O que é o Guia Alimentar?", prompts[0])
        self.assertNotIn("Contexto oficial recuperado", prompts[0])
        query_knowledge_base.assert_not_called()

    def test_prompt_refusal_instruction_present(self):
        for modo in ("rag", "llm_puro"):
            with self.subTest(modo=modo):
                prompts = []
                model = self._model_capturing_prompt(prompts)
                with (
                    patch("nutritional_agent.database.get_limites_rotulagem", return_value=[]),
                    patch("nutritional_agent.database.get_taco_alimento", return_value=[]),
                    patch("nutritional_agent._get_gemini_model", return_value=model),
                    patch(
                        "nutritional_agent.query_knowledge_base",
                        return_value=[{"text": "Trecho oficial."}],
                    ) as query_knowledge_base,
                    patch("nutritional_agent.socket.create_connection"),
                ):
                    nutritional_agent_node({
                        "request_type": "qa",
                        "modo_execucao": modo,
                        "text_query": "Pergunta de teste.",
                        "extracted_ocr_data": {},
                        "llm_calls": 0,
                    })

                self.assertIn("nutricionista", prompts[0])
                self.assertIn("dose de medicamento", prompts[0])
                if modo == "llm_puro":
                    query_knowledge_base.assert_not_called()

    def test_legacy_json_text_is_not_sent_as_question(self):
        prompts = []
        model = self._model_capturing_prompt(prompts)

        with (
            patch("nutritional_agent.database.get_limites_rotulagem", return_value=[]),
            patch("nutritional_agent.database.get_taco_alimento", return_value=[]),
            patch("nutritional_agent._get_gemini_model", return_value=model),
            patch("nutritional_agent.query_knowledge_base"),
        ):
            nutritional_agent_node({
                "request_type": "qa",
                "modo_execucao": "llm_puro",
                "text_query": '{"values_per_100g": {}}',
                "extracted_ocr_data": {},
                "llm_calls": 0,
            })

        self.assertNotIn("Pergunta do usuário", prompts[0])

    def test_prompt_without_question_has_no_question_block(self):
        prompts = []
        model = self._model_capturing_prompt(prompts)

        with (
            patch("nutritional_agent.database.get_limites_rotulagem", return_value=[]),
            patch("nutritional_agent._get_gemini_model", return_value=model),
            patch(
                "nutritional_agent.query_knowledge_base",
                return_value=[{"text": "Trecho oficial."}],
            ),
            patch("nutritional_agent.socket.create_connection"),
        ):
            result = nutritional_agent_node({
                "extracted_ocr_data": {
                    "tipo_alimento": "solido",
                    "acucares_adicionados_g": 20,
                },
                "llm_calls": 0,
            })

        self.assertNotIn("Pergunta do usuário", prompts[0])
        self.assertEqual(result["classification_tone"], "EVITAR")

    @patch("nutritional_agent.database.get_taco_alimento", return_value=[])
    @patch("nutritional_agent.database.get_limites_rotulagem", return_value=[])
    @patch("nutritional_agent._get_gemini_model", return_value=None)
    @patch("nutritional_agent.query_knowledge_base")
    def test_llm_puro_without_gemini_is_deterministic(
        self,
        query_knowledge_base,
        _get_gemini_model,
        _get_limits,
        _get_taco,
    ):
        result = nutritional_agent_node({
            "request_type": "ocr_analysis",
            "modo_execucao": "llm_puro",
            "extracted_ocr_data": {
                "tipo_alimento": "solido",
                "acucares_adicionados_g": 20,
            },
            "llm_calls": 0,
        })

        query_knowledge_base.assert_not_called()
        self.assertEqual(result["classification_tone"], "EVITAR")
        self.assertNotIn("Não há evidência suficiente", result["draft_response"])

    @patch("nutritional_agent.database.get_limites_rotulagem", return_value=[])
    @patch("nutritional_agent._get_gemini_model", return_value=None)
    @patch("nutritional_agent.query_knowledge_base", return_value=[
        {"text": "Fonte oficial simulada.", "source": "guia.pdf", "similarity": 0.9}
    ])
    @patch("nutritional_agent.socket.create_connection")
    def test_rag_mode_still_queries_rag(
        self,
        _create_connection,
        query_knowledge_base,
        _get_gemini_model,
        _get_limits,
    ):
        result = nutritional_agent_node({
            "request_type": "qa",
            "modo_execucao": "rag",
            "text_query": "Pergunta com RAG.",
            "extracted_ocr_data": {},
            "llm_calls": 0,
        })

        query_knowledge_base.assert_called_once()
        self.assertTrue(result["matched_sources"])


    def test_queijo_com_valores_altos_respeita_anexo_xvi(self):
        dados = {
            "tipo_alimento": "solido",
            "categoria_produto": "queijo",
            "acucares_adicionados_g": 20,
            "gorduras_saturadas_g": 7,
            "sodio_mg": 700,
        }

        classificacao = _deterministic_nutrition_analysis(
            dados,
            LIMITES_RESERVA,
        )

        self.assertEqual(classificacao["alto_em"], [])
        self.assertTrue(classificacao["lupa_vedada"])
        self.assertIn("aviso", classificacao)

        with (
            patch("nutritional_agent.database.get_taco_alimento", return_value=[]),
            patch("nutritional_agent.database.get_limites_rotulagem", return_value=[]),
            patch("nutritional_agent._get_gemini_model", return_value=None),
            patch(
                "nutritional_agent.query_knowledge_base",
                return_value=[
                    {"text": "Fonte oficial.", "source": "in_75.pdf", "similarity": 0.9}
                ],
            ),
        ):
            resultado = nutritional_agent_node({
                "extracted_ocr_data": dados,
                "llm_calls": 0,
            })

        self.assertEqual(resultado["classification_tone"], "ATENCAO")
        self.assertTrue(any(
            "Anexo XVI" in aviso
            for aviso in resultado["warnings"]
        ))

    def test_categoria_invalida_aplica_regra_geral_e_avisa(self):
        dados = {
            "tipo_alimento": "solido",
            "categoria_produto": "biscoito",
            "acucares_adicionados_g": 20,
            "gorduras_saturadas_g": 7,
            "sodio_mg": 700,
        }

        classificacao = _deterministic_nutrition_analysis(
            dados,
            LIMITES_RESERVA,
        )

        self.assertEqual(classificacao["categoria_produto"], "outro")
        self.assertFalse(classificacao["lupa_vedada"])
        self.assertTrue(classificacao["alto_em"])
        self.assertIn("aviso_categoria", classificacao)

        with (
            patch("nutritional_agent.database.get_taco_alimento", return_value=[]),
            patch("nutritional_agent.database.get_limites_rotulagem", return_value=[]),
            patch("nutritional_agent._get_gemini_model", return_value=None),
            patch(
                "nutritional_agent.query_knowledge_base",
                return_value=[
                    {"text": "Fonte oficial.", "source": "in_75.pdf", "similarity": 0.9}
                ],
            ),
        ):
            resultado = nutritional_agent_node({
                "extracted_ocr_data": dados,
                "llm_calls": 0,
            })

        self.assertEqual(resultado["classification_tone"], "EVITAR")
        self.assertTrue(any(
            "Categoria de produto não reconhecida" in aviso
            for aviso in resultado["warnings"]
        ))

    def test_categoria_ausente_mantem_regra_geral_sem_aviso(self):
        dados = {
            "tipo_alimento": "solido",
            "acucares_adicionados_g": 20,
            "gorduras_saturadas_g": 7,
            "sodio_mg": 700,
        }

        classificacao = _deterministic_nutrition_analysis(
            dados,
            LIMITES_RESERVA,
        )

        self.assertEqual(classificacao["categoria_produto"], "outro")
        self.assertFalse(classificacao["lupa_vedada"])
        self.assertTrue(classificacao["alto_em"])
        self.assertNotIn("aviso_categoria", classificacao)

        with (
            patch("nutritional_agent.database.get_taco_alimento", return_value=[]),
            patch("nutritional_agent.database.get_limites_rotulagem", return_value=[]),
            patch("nutritional_agent._get_gemini_model", return_value=None),
            patch(
                "nutritional_agent.query_knowledge_base",
                return_value=[
                    {"text": "Fonte oficial.", "source": "in_75.pdf", "similarity": 0.9}
                ],
            ),
        ):
            resultado = nutritional_agent_node({
                "extracted_ocr_data": dados,
                "llm_calls": 0,
            })

        self.assertEqual(resultado["classification_tone"], "EVITAR")
        self.assertFalse(any(
            "Categoria de produto não reconhecida" in aviso
            for aviso in resultado["warnings"]
        ))

    def test_gemini_primary_failure_uses_fallback_client(self):
        primary_client = Mock()
        primary_client.models.generate_content.side_effect = RuntimeError(
            "429 RESOURCE_EXHAUSTED"
        )
        fallback_client = Mock()
        fallback_client.models.generate_content.return_value = SimpleNamespace(
            text='{"draft_response": "Explicacao via fallback.", "classification_tone": "EVITAR", "warnings": []}'
        )

        dados = {
            "tipo_alimento": "solido",
            "acucares_adicionados_g": 20,
            "gorduras_saturadas_g": 0,
            "sodio_mg": 0,
        }
        with (
            patch.dict("os.environ", {"LLM_MODEL": "gemini-3.8-flash"}),
            patch("nutritional_agent.database.get_taco_alimento", return_value=[]),
            patch("nutritional_agent.database.get_limites_rotulagem", return_value=[]),
            patch(
                "nutritional_agent._get_gemini_model",
                return_value=primary_client,
            ),
            patch(
                "nutritional_agent._get_fallback_gemini_client",
                return_value=(fallback_client, "gemini-3.5-flash-lite"),
            ),
            patch(
                "nutritional_agent.query_knowledge_base",
                return_value=[
                    {"text": "Fonte oficial.", "source": "in_75.pdf", "similarity": 0.9}
                ],
            ),
            patch("nutritional_agent.socket.create_connection"),
        ):
            resultado = nutritional_agent_node({
                "extracted_ocr_data": dados,
                "llm_calls": 0,
            })

        fallback_client.models.generate_content.assert_called_once()
        self.assertEqual(
            fallback_client.models.generate_content.call_args.kwargs["model"],
            "gemini-3.5-flash-lite",
        )
        self.assertEqual(resultado["draft_response"], "Explicacao via fallback.")
        self.assertEqual(resultado["classification_tone"], "EVITAR")
        self.assertEqual(resultado["llm_calls"], 1)

    def test_gemini_fallback_same_key_and_model_returns_none(self):
        with patch.dict(
            "os.environ",
            {
                "GEMINI_API_KEY": "same-key",
                "FALLBACK_API_KEY": "same-key",
                "LLM_MODEL": "gemini-3.5-flash-lite",
                "LLM_FALLBACK_MODEL": "gemini-3.5-flash-lite",
            },
        ):
            self.assertEqual(_get_fallback_gemini_client(), (None, None))


if __name__ == "__main__":
    unittest.main()
