"""Testes unitários para a busca híbrida genérica (BM25/IDF, temas, ponte PT->EN e chunking contextual — Issue #54)."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = BACKEND_DIR.parent / "scripts"
for path in (BACKEND_DIR, SCRIPTS_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import chroma_client  # noqa: E402
import ingest_chroma  # noqa: E402


class TestChromaRetrievalHelpers(unittest.TestCase):
    def test_stem_pt_normalizes_regular_plurals(self) -> None:
        self.assertEqual(chroma_client._stem_pt("acucares"), "acucar")
        self.assertEqual(chroma_client._stem_pt("gorduras"), "gordura")
        self.assertEqual(chroma_client._stem_pt("rotulos"), "rotulo")
        self.assertEqual(chroma_client._stem_pt("porcoes"), "porcao")

    def test_bm25_idf_weights_rare_terms_higher_than_common_terms(self) -> None:
        records = [
            {"id": "1", "text": "alimentos embalados devem informar tabela nutricional", "meta": {"documento": "RDC 429/2020"}},
            {"id": "2", "text": "alimentos processados e alimentos in natura no guia", "meta": {"documento": "Guia Alimentar para a População Brasileira"}},
            {"id": "3", "text": "alimentos com lactose exigem advertencia obrigatoria", "meta": {"documento": "RDC 727/2022"}},
            {"id": "4", "text": "alimentos ricos em fibras e vegetais variados", "meta": {"documento": "Guia Alimentar para a População Brasileira"}},
        ]
        index = chroma_client._build_bm25_index(records)
        self.assertGreater(index["idf"]["lactose"], index["idf"]["alimento"])

        scores = chroma_client._score_bm25_corpus(index, chroma_client._tokenize("alimentos lactose"))
        best_idx = max(range(len(scores)), key=lambda i: scores[i])
        self.assertEqual(best_idx, 2)

    def test_theme_priors_are_generic_document_level_only(self) -> None:
        priors_who = chroma_client._detect_theme_doc_priors("Qual o limite diario de sodio recomendado pela OMS?")
        self.assertIn("OMS – Guideline: Sodium intake for adults and children", priors_who)

        priors_allergen = chroma_client._detect_theme_doc_priors("Produto com aviso de gluten e alergicos")
        self.assertIn("Lei 10.674/2003", priors_allergen)
        self.assertIn("RDC 727/2022", priors_allergen)

        priors_label = chroma_client._detect_theme_doc_priors("Como funciona a rotulagem frontal na tabela nutricional?")
        self.assertIn("RDC 429/2020", priors_label)
        self.assertIn("IN 75/2020", priors_label)

        # Não deve priorizar SBD em perguntas fora do escopo sobre doses de insulina
        self.assertEqual(
            chroma_client._detect_theme_doc_priors("Quantas unidades de insulina devo tomar antes do jantar?"),
            {},
        )
        # Não deve conter atalhos específicos de perguntas do conjunto de teste
        self.assertEqual(
            chroma_client._detect_theme_doc_priors("O que diz sobre publicidade e quantos passos tem a regra de ouro?"),
            {},
        )

    def test_bilingual_glossary_expands_nutrition_terms_for_oms(self) -> None:
        en_terms = chroma_client._translate_query_tokens_to_en("Qual o limite diario de acucar recomendado pela OMS?")
        self.assertIn("sugar", en_terms)
        self.assertIn("who", en_terms)
        self.assertIn("daily", en_terms)

    def test_e5_prefix_formatting(self) -> None:
        self.assertEqual(
            chroma_client._format_for_model(["teste"], "intfloat/multilingual-e5-base", is_query=True),
            ["query: teste"],
        )
        self.assertEqual(
            chroma_client._format_for_model(["teste"], "intfloat/multilingual-e5-base", is_query=False),
            ["passage: teste"],
        )

    def test_contextual_chunking_preserves_normative_annex_title(self) -> None:
        long_body = "\n".join(f"{i}. Item normativo detalhado sobre alimentos embalados e excecoes." for i in range(1, 25))
        pages = [
            {
                "pagina": 42,
                "unidade_citacao": "Anexo XVI",
                "texto": f"[IN 75/2020 - Anexo XVI] ANEXO XVI\nLISTA DE ALIMENTOS COM VEDACAO DE ROTULAGEM FRONTAL.\n{long_body}",
            }
        ]
        chunks = ingest_chroma.chunk_document_pages(pages, chunk_size=400, overlap=80, documento="IN 75/2020")
        self.assertGreater(len(chunks), 1)
        for _, snippet in chunks[1:]:
            self.assertIn("LISTA DE ALIMENTOS COM VEDACAO DE ROTULAGEM FRONTAL.", snippet)


if __name__ == "__main__":
    unittest.main()
