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

    def test_onnx_embedder_candidates_exclude_vnni_and_prefer_fp32(self) -> None:
        candidates = chroma_client._select_onnx_embedder_candidates("intfloat/multilingual-e5-base")
        self.assertEqual(candidates[0], "onnx/model.onnx")
        self.assertNotIn("onnx/model_qint8_avx512_vnni.onnx", candidates)

    def test_collection_creation_records_embedding_file_metadata(self) -> None:
        captured: dict[str, object] = {}

        class _DummyClient:
            def get_collection(self, name: str) -> object:
                raise RuntimeError("not found")

            def create_collection(self, name: str, metadata: dict[str, str]) -> object:
                captured["name"] = name
                captured["metadata"] = metadata
                return {"name": name, "metadata": metadata}

        chroma_client._EMBEDDER_ARTIFACT_CACHE[chroma_client.EMBEDDING_MODEL] = "onnx/model.onnx"
        chroma_client._get_or_create_collection_safe(_DummyClient(), "col_teste_v3")
        meta = captured["metadata"]
        assert isinstance(meta, dict)
        self.assertEqual(meta["embedding_model"], chroma_client.EMBEDDING_MODEL)
        self.assertEqual(meta["embedding_file"], "onnx/model.onnx")

    def test_single_vs_batch_embedding_cosine_similarity_ge_0999(self) -> None:
        """Issue #86: o mesmo texto isolado e dentro de lote de 64 (com padding) deve ter cos >= 0,999."""
        chroma_client._EMBEDDER_CACHE.clear()
        chroma_client._EMBEDDER_ARTIFACT_CACHE.clear()

        probes = [
            "ALERGICOS: CONTEM LEITE, TRIGO E DERIVADOS DE SOJA.",
            "A rotulagem nutricional frontal deve indicar alto teor de acucares adicionados, gorduras saturadas e sodio.",
            "Prefira sempre alimentos in natura ou minimamente processados e preparacoes culinarias a alimentos ultraprocessados.",
            "WHO recommends reducing sodium intake to <2 g/day sodium (5 g/day salt) in adults to reduce blood pressure.",
            "CONTEM LACTOSE deve ser declarado quando a quantidade for superior a 100 mg por 100 g ou 100 ml do alimento.",
            (
                "[IN 75/2020 - Anexo XV] ANEXO XV LIMITES DE ACUCARES ADICIONADOS, GORDURAS SATURADAS E SODIO "
                "PARA FINS DE DECLARACAO DA ROTULAGEM NUTRICIONAL FRONTAL. Solidos: acucares adicionados >= 15 g "
                "por 100 g; gorduras saturadas >= 6 g por 100 g; sodio >= 600 mg por 100 g. Liquidos: acucares "
                "adicionados >= 7,5 g por 100 ml; gorduras saturadas >= 3 g por 100 ml; sodio >= 300 mg por 100 ml."
            ),
        ]

        single_probe = chroma_client.embed_texts([probes[0]], is_query=False)
        if not single_probe:
            self.skipTest("Motor de embeddings (onnxruntime/sentence_transformers) indisponivel neste ambiente.")

        # Monta um lote de 64 textos de comprimentos muito distintos para forçar padding máximo até 512 tokens
        padding_fillers = [
            ("Texto regulatorio extenso sobre composicao nutricional e rotulagem de alimentos embalados. " * ((i % 9) + 1)).strip()
            for i in range(64 - len(probes))
        ]
        batch_64 = probes + padding_fillers
        self.assertEqual(len(batch_64), 64)

        batch_vecs = chroma_client.embed_texts(batch_64, is_query=False)
        assert batch_vecs is not None
        self.assertEqual(len(batch_vecs), 64)

        for idx, text in enumerate(probes):
            solo = chroma_client.embed_texts([text], is_query=False)
            assert solo is not None
            v_solo = solo[0]
            v_batch = batch_vecs[idx]
            cos_sim = sum(a * b for a, b in zip(v_solo, v_batch, strict=True))
            self.assertGreaterEqual(
                cos_sim,
                0.999,
                msg=f"Desalinhamento solo x lote no texto {idx}: cos={cos_sim:.6f}",
            )


if __name__ == "__main__":
    unittest.main()
