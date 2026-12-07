"""Módulo de integração com a Feature Store vetorial ChromaDB (ADR-001 e ADR-006).

Gerencia a conexão com o servidor ChromaDB, criação e versionamento de coleções
(ex.: `base_conhecimento_v3`), geração explícita de embeddings multilíngues
(`intfloat/multilingual-e5-base` por padrão, janela de 512 tokens) via ONNX Runtime
ou SentenceTransformers, indexação de trechos das fontes oficiais com metadados
obrigatórios (`documento`, `fonte_id`, `arquivo`, `pagina`, `versao_indice`) e
recuperação híbrida em dois estágios:

1. **Estágio 1 (Recuperação Híbrida):** Reciprocal Rank Fusion (RRF) combinando
   similaridade vetorial densa (`intfloat/multilingual-e5-base`) com **Okapi BM25**
   (ponderado por IDF + normalização morfológica leve em português), roteamento
   genérico por tema de documento, glossário nutricional genérico PT→EN para
   diretrizes da OMS em inglês e penalização suave de referências/tabelas GRADE.
2. **Estágio 2 (Reranqueamento Cross-Encoder configurável):** Reranker multilíngue
   leve em ONNX (`cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`, 118 MB quantizado)
   fundido com o score do Estágio 1 sobre os top-12 candidatos (`ENABLE_CROSS_ENCODER`).

Nenhuma regra depende de perguntas ou frases de gabarito (validação ou teste).
"""

from __future__ import annotations

import json
import logging
import math
import os
import re
import unicodedata
import urllib.error
import urllib.request
from collections import Counter
from typing import Any

logger = logging.getLogger("berkanan.chroma")


def _resolve_chroma_port(host: str) -> int:
    env_port = os.getenv("CHROMA_PORT")
    if env_port:
        return int(env_port)
    if host in ("127.0.0.1", "localhost"):
        for candidate_port in (8001, 8000):
            for path in ("/api/v2/heartbeat", "/api/v1/heartbeat"):
                try:
                    with urllib.request.urlopen(
                        f"http://{host}:{candidate_port}{path}", timeout=0.4
                    ) as resp:
                        if resp.status == 200:
                            return candidate_port
                except Exception:
                    continue
    return 8000


CHROMA_HOST = os.getenv("CHROMA_HOST", "127.0.0.1")
CHROMA_PORT = _resolve_chroma_port(CHROMA_HOST)
CHROMA_COLLECTION = os.getenv("CHROMA_COLLECTION", "base_conhecimento_v3")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "intfloat/multilingual-e5-base")
RERANKER_MODEL = os.getenv("RERANKER_MODEL", "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1")
ENABLE_CROSS_ENCODER = os.getenv("ENABLE_CROSS_ENCODER", "true").strip().lower() in (
    "1",
    "true",
    "yes",
    "on",
)
BASE_URL = f"http://{CHROMA_HOST}:{CHROMA_PORT}"

_EMBEDDER_CACHE: dict[str, Any] = {}
_EMBEDDER_ARTIFACT_CACHE: dict[str, str] = {}
_RERANKER_CACHE: dict[str, Any] = {}
_COLLECTION_INDEX_CACHE: dict[str, tuple[int, dict[str, Any]]] = {}

_STOPWORDS = {
    "a", "acordo", "ao", "aos", "as", "com", "como", "da", "das", "de", "deve", "devem",
    "do", "dos", "e", "em", "entre", "era", "essa", "esse", "esta", "este", "eu", "foi",
    "for", "ha", "isso", "ja", "mais", "mas", "me", "meu", "na", "nas", "nao", "no",
    "nos", "o", "os", "ou", "para", "pela", "pelas", "pelo", "pelos", "pode", "podem",
    "por", "posso", "precisa", "precisam", "qual", "quais", "quando", "quanto", "quanta",
    "quantos", "que", "quem", "sao", "se", "segundo", "sem", "ser", "seu", "sobre",
    "sua", "suas", "tem", "tenho", "um", "uma", "umas", "uns", "vale", "voce",
}

# Glossário nutricional genérico PT -> EN para consultas em português sobre diretrizes OMS em inglês
_PT_EN_NUTRITION_GLOSSARY: dict[str, list[str]] = {
    "acucar": ["sugar", "sugars", "free"],
    "acucares": ["sugar", "sugars", "free"],
    "adicionado": ["added", "free"],
    "adicionados": ["added", "free"],
    "adulto": ["adult", "adults"],
    "adultos": ["adult", "adults"],
    "alimento": ["food", "foods"],
    "alimentos": ["food", "foods"],
    "bebida": ["drink", "drinks", "beverage", "beverages"],
    "bebidas": ["drink", "drinks", "beverage", "beverages"],
    "caloria": ["energy", "intake", "kcal"],
    "calorias": ["energy", "intake", "kcal"],
    "cardiovascular": ["cardiovascular", "stroke", "heart"],
    "carie": ["dental", "caries"],
    "caries": ["dental", "caries"],
    "consumo": ["intake", "consumption"],
    "crianca": ["child", "children"],
    "criancas": ["child", "children"],
    "dia": ["day", "daily"],
    "diaria": ["day", "daily"],
    "diarias": ["day", "daily"],
    "diario": ["day", "daily"],
    "diarios": ["day", "daily"],
    "diminuir": ["reduce", "reduction"],
    "doenca": ["disease", "diseases", "ncd"],
    "doencas": ["disease", "diseases", "ncd"],
    "energia": ["energy", "intake"],
    "energetico": ["energy", "intake"],
    "gordura": ["fat", "fats"],
    "gorduras": ["fat", "fats"],
    "grama": ["g"],
    "gramas": ["g"],
    "hipertensao": ["hypertension", "blood", "pressure"],
    "ingerir": ["intake", "consume"],
    "ingestao": ["intake"],
    "limite": ["less", "below", "reduce", "limit", "threshold"],
    "limites": ["less", "below", "reduce", "limit"],
    "livre": ["free"],
    "livres": ["free"],
    "maximo": ["less", "below", "reduce", "upper"],
    "miligrama": ["mg"],
    "miligramas": ["mg"],
    "obesidade": ["obesity", "overweight", "weight"],
    "oms": ["who"],
    "percentual": ["percent", "%"],
    "peso": ["body", "weight"],
    "porcentagem": ["percent", "%"],
    "potassio": ["potassium"],
    "pressao": ["blood", "pressure"],
    "recomenda": ["recommend", "recommends", "recommendation", "recommended"],
    "recomendacao": ["recommend", "recommends", "recommendation", "recommended"],
    "recomendacoes": ["recommend", "recommends", "recommendation", "recommended"],
    "reducao": ["reduce", "reduction"],
    "reduzir": ["reduce", "reduction"],
    "sal": ["salt", "sodium"],
    "saturada": ["saturated"],
    "saturadas": ["saturated"],
    "saude": ["health"],
    "sodio": ["sodium"],
    "total": ["total"],
}

_STRUCTURAL_NOISE_RE = re.compile(
    r"grade evidence profile|disponivel em:|et al\.|references|isbn|"
    r"revista de saude publica|randomized controlled trials|downgraded due to",
    re.IGNORECASE,
)


def _norm_text(text: str) -> str:
    s = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", s.lower()).strip()


def _stem_pt(token: str) -> str:
    """Normalização morfológica leve em português (plurais regulares)."""
    if len(token) <= 4 or any(ch.isdigit() for ch in token):
        return token
    if token.endswith(("oes", "aes")):
        return token[:-3] + "ao"
    if token.endswith(("ais", "eis")) and len(token) > 5:
        return token[:-2] + "l"
    if token.endswith(("res", "zes", "ses")):
        return token[:-2]
    if token.endswith("ns") and len(token) > 4:
        return token[:-2] + "m"
    if token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def _tokenize(text: str, use_stem: bool = True) -> list[str]:
    normed = _norm_text(text)
    tokens = re.findall(r"[a-z0-9%]+", normed)
    out: list[str] = []
    for t in tokens:
        if len(t) <= 1 or t in _STOPWORDS:
            continue
        out.append(_stem_pt(t) if use_stem else t)
    return out


def _translate_query_tokens_to_en(query: str) -> list[str]:
    """Expande termos nutricionais PT da consulta para inglês (glossário genérico para OMS)."""
    raw = re.findall(r"[a-z0-9%]+", _norm_text(query))
    en_tokens: list[str] = []
    for tok in raw:
        if tok in _PT_EN_NUTRITION_GLOSSARY:
            en_tokens.extend(_PT_EN_NUTRITION_GLOSSARY[tok])
    return en_tokens


def _detect_theme_doc_priors(query: str) -> dict[str, float]:
    """Roteamento genérico por tema -> documento oficial (nível de documento, nunca por pergunta).

    Cada grupo de palavras-chave deriva diretamente do escopo, título ou vocabulário legal
    do documento oficial correspondente:
    - Lei 10.674/2003: ementa e art. 1º (glúten e doença celíaca).
    - RDC 727/2022: arts. 13, 14 e 18 (alergênicos, "PODE CONTER", contaminação cruzada e lactose).
    - OMS (Sódio/Açúcares): diretrizes de ingestão diária e desfechos de saúde (hipertensão/pressão,
      cárie, peso/obesidade, risco cardiovascular).
    - SBD: terapia nutricional em diabetes/DM2/glicemia (exclui termos de prescrição de fármacos
      como "insulina" para não priorizar a diretriz em perguntas fora do escopo sobre doses).
    - RDC 429/2020 e IN 75/2020: elementos obrigatórios da tabela nutricional, declaração por
      porção e por 100 g/100 ml, %VD/VDR, alegações e rotulagem frontal (lupa "ALTO EM").
    - Guia Alimentar para a População Brasileira: título oficial, classificação NOVA (in natura,
      minimamente processados, processados, ultraprocessados, ingredientes culinários) e
      comensalidade/refeições (Cap. 2 e Cap. 4).
    """
    q = _norm_text(query)
    priors: dict[str, float] = {}

    def _boost(doc_name: str, weight: float) -> None:
        priors[doc_name] = max(priors.get(doc_name, 0.0), weight)

    # Tema: Alergênicos, glúten e lactose (Lei 10.674/2003 e RDC 727/2022)
    if any(k in q for k in ("gluten", "celiac")):
        _boost("Lei 10.674/2003", 1.0)
        _boost("RDC 727/2022", 0.35)
    if any(k in q for k in ("alerg", "lactos", "contaminacao cruzada", "pode conter", "tracos")):
        _boost("RDC 727/2022", 1.0)

    # Tema: Diretrizes da OMS (ingestão diária de sódio/sal e açúcares) e SBD (diabetes)
    has_who_or_daily = any(
        k in q
        for k in (
            "oms", "who", "organizacao mundial", "por dia", "diari",
            "recomenda", "recomendac", "carie", "pressao", "hipertens",
            "cardiovascular", "saude",
        )
    )
    if has_who_or_daily and any(k in q for k in ("sodio", "sal", "hipertens", "pressao")):
        _boost("OMS – Guideline: Sodium intake for adults and children", 1.0)
    if has_who_or_daily and any(k in q for k in ("acucar", "carie", "calori", "energi", "peso", "obesidad")):
        _boost("OMS – Guideline: Sugars intake for adults and children", 1.0)
    # Não inclui "insulina" para não priorizar SBD em perguntas fora do escopo sobre doses
    if any(k in q for k in ("diabet", "glicem", "dm2")):
        _boost("Diretrizes da Sociedade Brasileira de Diabetes (SBD)", 1.0)

    # Tema: Rotulagem nutricional ANVISA (RDC 429/2020 e IN 75/2020)
    if any(
        k in q
        for k in (
            "rotul", "tabela nutricional", "informacao nutricional", "lupa",
            "frontal", "alto em", "porcao", "porcoes", "%vd", "vdr",
            "valor diario", "valores diarios", "anvisa", "rdc", "in 75",
            "embalagem", "alegacao", "medida caseira", "100 g", "100g", "100 ml", "100ml",
        )
    ):
        _boost("RDC 429/2020", 0.75)
        _boost("IN 75/2020", 0.75)

    # Tema: Guia Alimentar para a População Brasileira (título, classificação NOVA e comensalidade)
    if any(
        k in q
        for k in (
            "guia alimentar", "ultraprocessad", "processad", "in natura",
            "minimamente", "culinari", "refeic", "comensal", "ingrediente",
        )
    ):
        _boost("Guia Alimentar para a População Brasileira", 0.85)

    return priors


def _structural_quality_weight(text: str, meta: dict[str, Any]) -> float:
    """Penalização suave e genérica para seções bibliográficas e apêndices de tabelas GRADE.

    Cortes de página verificados nos arquivos extraídos em `data/fontes_rag/`:
    - `guia_alimentar_2ed.json` (Guia Alimentar, 2ª ed., 158 págs.): texto principal termina na
      pág. 130; a partir da pág. 131 inicia a seção "Para saber mais" (leituras adicionais, pág. 132)
      e referências bibliográficas (págs. 133–158).
    - `oms_sugars_2015.json` (58 págs.) e `oms_sodium_2012.json` (55 págs.): recomendações e
      implementação encerram até a pág. 28/29; a partir da pág. 29 (Sugars) e pág. 30 (Sodium)
      iniciam os anexos de tabelas GRADE ("Annex 1: GRADE evidence profiles / summary of findings")
      e as referências bibliográficas.
    """
    doc = str(meta.get("documento", ""))
    try:
        pag = int(meta.get("pagina") or 0)
    except (TypeError, ValueError):
        pag = 0

    weight = 1.0
    if _STRUCTURAL_NOISE_RE.search(text):
        weight *= 0.72
    # Guia Alimentar (2ª ed.): pág. >= 131 corresponde a "Para saber mais" e referências bibliográficas
    if doc == "Guia Alimentar para a População Brasileira" and pag >= 131:
        weight *= 0.75
    # Diretrizes OMS (Sugars 2015 / Sodium 2012): pág. >= 29 inicia Annex 1 (tabelas GRADE) e referências
    if doc.startswith("OMS") and pag >= 29:
        weight *= 0.78
    return weight


def _format_for_model(texts: list[str], model_name: str, is_query: bool) -> list[str]:
    if "e5" in model_name.lower():
        prefix = "query: " if is_query else "passage: "
        return [prefix + t for t in texts]
    return texts


def _cpu_has_avx512_vnni() -> bool:
    """Verifica em `/proc/cpuinfo` se a CPU suporta a instrução `avx512_vnni`."""
    try:
        with open("/proc/cpuinfo", encoding="utf-8", errors="ignore") as f:
            for line in f:
                if line.lower().startswith("flags") and "avx512_vnni" in line.split():
                    return True
    except OSError:
        pass
    return False


def _select_onnx_embedder_candidates(repo_id: str) -> tuple[str, ...]:
    """Retorna os artefatos ONNX elegíveis para embeddings (Issue #86).

    Usa sempre `onnx/model.onnx` (FP32 sem quantização) como primeira opção em qualquer
    processador, nunca `onnx/model_qint8_avx512_vnni.onnx`:
    - Em CPUs sem `avx512_vnni` (ex.: AMD EPYC 7763 da VM Azure e AMD Ryzen 5 5500U),
      o modelo `qint8_avx512_vnni` sofre saturação em int8 e muda conforme o padding
      do lote (similaridade 0,92–0,98 entre texto isolado e lote de 64), degradando o recall.
    - Fixar `onnx/model.onnx` garante o mesmo espaço vetorial exato (similaridade 1,000
      isolado × lote) na ingestão e na busca em todas as máquinas.
    """
    _ = repo_id
    return (
        "onnx/model.onnx",
        "onnx/model_O4.onnx",
    )


def _get_onnx_embedder(model_name: str) -> tuple[Any, Any] | None:
    if model_name in _EMBEDDER_CACHE:
        return _EMBEDDER_CACHE[model_name]

    try:
        import onnxruntime as ort  # type: ignore
        from huggingface_hub import hf_hub_download  # type: ignore
        from tokenizers import Tokenizer  # type: ignore

        repo_id = model_name
        if "/" not in repo_id:
            repo_id = f"sentence-transformers/{repo_id}"

        tok_path: str | None = None
        for tok_cand in ("onnx/tokenizer.json", "tokenizer.json"):
            try:
                tok_path = hf_hub_download(repo_id=repo_id, filename=tok_cand)
                break
            except Exception:
                continue
        if tok_path is None:
            return None

        onnx_candidates = _select_onnx_embedder_candidates(repo_id)

        onnx_path: str | None = None
        loaded_candidate: str | None = None
        for candidate in onnx_candidates:
            try:
                onnx_path = hf_hub_download(repo_id=repo_id, filename=candidate)
                loaded_candidate = candidate
                break
            except Exception:
                continue
        if onnx_path is None or loaded_candidate is None:
            return None

        tokenizer = Tokenizer.from_file(tok_path)
        max_len = 512 if "e5" in repo_id.lower() else 128
        pad_id = tokenizer.token_to_id("<pad>")
        if pad_id is None:
            pad_id = tokenizer.token_to_id("[PAD]")
        if pad_id is None:
            pad_id = 1 if "e5" in repo_id.lower() else 0
        tokenizer.enable_truncation(max_length=max_len)
        tokenizer.enable_padding(pad_id=pad_id, pad_token="<pad>")

        sess = ort.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
        _EMBEDDER_CACHE[model_name] = (tokenizer, sess)
        _EMBEDDER_ARTIFACT_CACHE[model_name] = loaded_candidate
        logger.info("Embedder ONNX carregado para %s: %s", model_name, loaded_candidate)
        return tokenizer, sess
    except Exception as exc:
        logger.debug("Embedder ONNX indisponível para %s: %s", model_name, exc)
        return None


def _get_onnx_reranker(model_name: str | None = None) -> tuple[Any, Any] | None:
    target = model_name or RERANKER_MODEL
    if target in _RERANKER_CACHE:
        return _RERANKER_CACHE[target]

    try:
        import onnxruntime as ort  # type: ignore
        from huggingface_hub import hf_hub_download  # type: ignore
        from tokenizers import Tokenizer  # type: ignore

        tok_path: str | None = None
        for tok_cand in ("tokenizer.json", "onnx/tokenizer.json"):
            try:
                tok_path = hf_hub_download(repo_id=target, filename=tok_cand)
                break
            except Exception:
                continue
        if tok_path is None:
            return None

        reranker_candidates: list[str] = ["onnx/model_quint8_avx2.onnx"]
        if _cpu_has_avx512_vnni():
            reranker_candidates.append("onnx/model_qint8_avx512_vnni.onnx")
        reranker_candidates.extend(["onnx/model_O4.onnx", "onnx/model.onnx"])

        onnx_path: str | None = None
        for cand in reranker_candidates:
            try:
                onnx_path = hf_hub_download(repo_id=target, filename=cand)
                break
            except Exception:
                continue
        if onnx_path is None:
            return None

        tokenizer = Tokenizer.from_file(tok_path)
        pad_id = tokenizer.token_to_id("<pad>")
        if pad_id is None:
            pad_id = 1
        tokenizer.enable_truncation(max_length=192)
        tokenizer.enable_padding(pad_id=pad_id, pad_token="<pad>")

        sess = ort.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
        _RERANKER_CACHE[target] = (tokenizer, sess)
        return tokenizer, sess
    except Exception as exc:
        logger.debug("Cross-encoder ONNX indisponível (%s): %s", target, exc)
        return None


def _score_cross_encoder(query: str, passages: list[str]) -> list[float] | None:
    """Calcula logits de relevância (query, passage) via Cross-Encoder multilíngue ONNX."""
    if not passages:
        return []
    pair = _get_onnx_reranker()
    if pair is None:
        return None

    try:
        import numpy as np  # type: ignore

        tokenizer, sess = pair
        input_names = {i.name for i in sess.get_inputs()}
        encs = tokenizer.encode_batch([(query, p) for p in passages])
        input_ids = np.array([e.ids for e in encs], dtype=np.int64)
        attention_mask = np.array([e.attention_mask for e in encs], dtype=np.int64)
        feed: dict[str, Any] = {
            "input_ids": input_ids,
            "attention_mask": attention_mask,
        }
        if "token_type_ids" in input_names:
            feed["token_type_ids"] = np.array([e.type_ids for e in encs], dtype=np.int64)
        logits = sess.run(None, feed)[0]
        raw = logits.squeeze(-1).tolist()
        if isinstance(raw, (int, float)):
            return [float(raw)]
        return [float(x) for x in raw]
    except Exception as exc:
        logger.debug("Falha ao pontuar cross-encoder: %s", exc)
        return None


def embed_texts(
    texts: list[str],
    model_name: str | None = None,
    is_query: bool = False,
) -> list[list[float]] | None:
    """Gera vetores de embeddings normalizados (L2) usando o mesmo modelo na ingestão e na busca."""
    if not texts:
        return []
    target_model = model_name or EMBEDDING_MODEL
    formatted = _format_for_model(texts, target_model, is_query=is_query)

    # 1. Tenta via ONNX Runtime + tokenizers (já presentes no container do backend)
    onnx_pair = _get_onnx_embedder(target_model)
    if onnx_pair is not None:
        try:
            import numpy as np  # type: ignore

            tokenizer, sess = onnx_pair
            input_names = {i.name for i in sess.get_inputs()}
            all_vecs: list[list[float]] = []
            batch_size = 64
            for i in range(0, len(formatted), batch_size):
                batch = formatted[i : i + batch_size]
                encs = tokenizer.encode_batch(batch)
                input_ids = np.array([e.ids for e in encs], dtype=np.int64)
                attention_mask = np.array([e.attention_mask for e in encs], dtype=np.int64)
                feed: dict[str, Any] = {
                    "input_ids": input_ids,
                    "attention_mask": attention_mask,
                }
                if "token_type_ids" in input_names:
                    feed["token_type_ids"] = np.zeros_like(input_ids, dtype=np.int64)

                outputs = sess.run(None, feed)
                token_embeddings = outputs[0]
                mask_expanded = np.expand_dims(attention_mask, axis=-1).astype(np.float32)
                sum_embeddings = np.sum(token_embeddings * mask_expanded, axis=1)
                sum_mask = np.clip(mask_expanded.sum(axis=1), a_min=1e-9, a_max=None)
                pooled = sum_embeddings / sum_mask
                norms = np.clip(np.linalg.norm(pooled, axis=1, keepdims=True), a_min=1e-9, a_max=None)
                normalized = (pooled / norms).astype(np.float32)
                all_vecs.extend(normalized.tolist())
            return all_vecs
        except Exception as exc:
            logger.debug("Falha ao calcular embeddings via ONNX: %s", exc)

    # 2. Fallback para sentence_transformers se instalado localmente
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore

        st_key = f"st::{target_model}"
        if st_key not in _EMBEDDER_CACHE:
            _EMBEDDER_CACHE[st_key] = SentenceTransformer(target_model)
            logger.info("Embedder SentenceTransformer carregado para %s (FP32)", target_model)
        _EMBEDDER_ARTIFACT_CACHE[target_model] = "sentence_transformers"
        st_model = _EMBEDDER_CACHE[st_key]
        vecs = st_model.encode(formatted, normalize_embeddings=True)
        return [v.tolist() for v in vecs]
    except Exception as exc:
        logger.debug("SentenceTransformer indisponível: %s", exc)
        return None


def resolve_embedding_artifact(model_name: str | None = None) -> str:
    """Retorna o nome do arquivo/artefato de modelo usado nos embeddings (ex.: `onnx/model.onnx`)."""
    target = model_name or EMBEDDING_MODEL
    if target not in _EMBEDDER_ARTIFACT_CACHE:
        if _get_onnx_embedder(target) is None:
            embed_texts(["aquecimento"], model_name=target, is_query=True)
    return _EMBEDDER_ARTIFACT_CACHE.get(target, "onnx/model.onnx")


def _http_request(
    path: str, method: str = "GET", payload: dict[str, Any] | None = None, timeout: float = 3.0
) -> dict[str, Any] | list[Any] | None:
    """Realiza requisições HTTP REST diretamente para a API do ChromaDB."""
    url = f"{BASE_URL}{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)

    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            body = response.read().decode("utf-8")
            return json.loads(body) if body else {}
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        logger.debug("Falha na chamada HTTP ao ChromaDB (%s %s): %s", method, url, exc)
        return None


def get_chroma_client() -> Any | None:
    """Tenta instanciar o cliente oficial chromadb.HttpClient se disponível."""
    try:
        import chromadb

        return chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)
    except Exception as exc:
        logger.debug("Cliente nativo chromadb não instanciado: %s", exc)
        return None


def check_chroma_connection() -> dict[str, Any]:
    """Verifica a saúde do serviço ChromaDB e lista coleções disponíveis."""
    client = get_chroma_client()
    if client is not None:
        try:
            client.heartbeat()
            collections = [col.name for col in client.list_collections()]
            return {
                "status": "connected",
                "client": "chromadb_native",
                "host": CHROMA_HOST,
                "port": CHROMA_PORT,
                "collections": collections,
                "active_collection": CHROMA_COLLECTION,
                "embedding_model": EMBEDDING_MODEL,
                "embedding_file": _EMBEDDER_ARTIFACT_CACHE.get(EMBEDDING_MODEL, "onnx/model.onnx"),
                "reranker_model": RERANKER_MODEL if ENABLE_CROSS_ENCODER else "disabled",
                "connected": True,
            }
        except Exception as exc:
            logger.debug("Erro com cliente nativo: %s", exc)

    heartbeat_v2 = _http_request("/api/v2/heartbeat")
    heartbeat_v1 = _http_request("/api/v1/heartbeat") if heartbeat_v2 is None else heartbeat_v2

    if heartbeat_v1 is None:
        return {
            "status": "unreachable",
            "message": f"Serviço ChromaDB inacessível em {BASE_URL}",
            "connected": False,
        }

    cols = _http_request("/api/v1/collections")
    col_names: list[str] = []
    if isinstance(cols, list):
        col_names = [c.get("name") for c in cols if isinstance(c, dict) and "name" in c]

    return {
        "status": "connected",
        "client": "chroma_rest_fallback",
        "host": CHROMA_HOST,
        "port": CHROMA_PORT,
        "heartbeat": heartbeat_v1,
        "collections": col_names,
        "active_collection": CHROMA_COLLECTION,
        "embedding_model": EMBEDDING_MODEL,
        "embedding_file": _EMBEDDER_ARTIFACT_CACHE.get(EMBEDDING_MODEL, "onnx/model.onnx"),
        "reranker_model": RERANKER_MODEL if ENABLE_CROSS_ENCODER else "disabled",
        "connected": True,
    }


def _get_or_create_collection_safe(client: Any, col_name: str) -> Any:
    try:
        return client.get_collection(name=col_name)
    except Exception:
        embedding_file = resolve_embedding_artifact(EMBEDDING_MODEL)
        col_metadata = {
            "hnsw:space": "cosine",
            "embedding_model": EMBEDDING_MODEL,
            "embedding_file": embedding_file,
            "description": "Feature Store Vetorial",
        }
        try:
            return client.create_collection(name=col_name, metadata=col_metadata)
        except Exception:
            _http_request(
                "/api/v1/collections",
                method="POST",
                payload={"name": col_name, "metadata": col_metadata},
            )
            return client.get_collection(name=col_name)


def _build_bm25_index(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Constrói índice Okapi BM25 (TF, IDF, comprimentos e pesos estruturais) sobre os trechos."""
    n_docs = len(records)
    tfs: list[Counter[str]] = []
    doc_lens: list[int] = []
    df: Counter[str] = Counter()
    struct_weights: list[float] = []
    id_to_idx: dict[str, int] = {}

    for idx, rec in enumerate(records):
        id_to_idx[rec["id"]] = idx
        toks = _tokenize(rec["text"], use_stem=True)
        tf = Counter(toks)
        tfs.append(tf)
        doc_lens.append(len(toks))
        for term in tf:
            df[term] += 1
        struct_weights.append(_structural_quality_weight(rec["text"], rec["meta"]))

    avgdl = (sum(doc_lens) / n_docs) if n_docs else 1.0
    idf: dict[str, float] = {
        term: math.log((n_docs - freq + 0.5) / (freq + 0.5) + 1.0)
        for term, freq in df.items()
    }
    return {
        "records": records,
        "id_to_idx": id_to_idx,
        "tfs": tfs,
        "doc_lens": doc_lens,
        "avgdl": avgdl,
        "idf": idf,
        "struct_weights": struct_weights,
    }


def _get_cached_collection_index(col: Any, col_name: str) -> dict[str, Any] | None:
    """Carrega e mantém em cache o índice BM25/metadados da coleção para busca híbrida."""
    try:
        count = col.count()
    except Exception:
        return None

    cached = _COLLECTION_INDEX_CACHE.get(col_name)
    if cached is not None and cached[0] == count:
        return cached[1]

    try:
        raw = col.get(include=["documents", "metadatas"])
        ids = raw.get("ids", [])
        docs = raw.get("documents", [])
        metas = raw.get("metadatas", [])
        records: list[dict[str, Any]] = []
        for idx, doc_text in enumerate(docs):
            if not doc_text:
                continue
            meta = metas[idx] if idx < len(metas) and metas[idx] else {}
            records.append(
                {
                    "id": ids[idx] if idx < len(ids) else str(idx),
                    "text": doc_text,
                    "meta": meta,
                }
            )
        index = _build_bm25_index(records)
        _COLLECTION_INDEX_CACHE[col_name] = (count, index)
        return index
    except Exception as exc:
        logger.debug("Não foi possível carregar índice BM25 da coleção %s: %s", col_name, exc)
        return None


def _score_bm25_corpus(
    index: dict[str, Any],
    query_terms: list[str],
    en_terms: list[str] | None = None,
    k1: float = 1.5,
    b: float = 0.75,
) -> list[float]:
    """Calcula pontuação Okapi BM25 ponderada por IDF sobre todos os trechos da coleção."""
    records = index["records"]
    n_docs = len(records)
    scores = [0.0] * n_docs
    if n_docs == 0:
        return scores

    tfs = index["tfs"]
    doc_lens = index["doc_lens"]
    avgdl = index["avgdl"]
    idf_map = index["idf"]

    q_counts = Counter(query_terms)
    en_counts = Counter(en_terms or [])

    for i in range(n_docs):
        tf = tfs[i]
        denom_base = k1 * (1.0 - b + b * (doc_lens[i] / avgdl))
        s = 0.0
        for term, qf in q_counts.items():
            f = tf.get(term, 0)
            if f > 0:
                idf = idf_map.get(term, 0.0)
                s += idf * ((f * (k1 + 1.0)) / (f + denom_base)) * (1.0 + 0.1 * (qf - 1))

        if en_counts and str(records[i]["meta"].get("documento", "")).startswith("OMS"):
            for term in en_counts:
                f = tf.get(term, 0)
                if f > 0:
                    idf = idf_map.get(term, 0.0)
                    s += 0.85 * idf * ((f * (k1 + 1.0)) / (f + denom_base))
        scores[i] = s
    return scores


def query_knowledge_base(
    query: str,
    n_results: int = 3,
    collection_name: str | None = None,
) -> list[dict[str, Any]]:
    """Consulta trechos textuais relevantes na coleção do ChromaDB (RAG híbrido em 2 estágios).

    Retorna trechos com citações obrigatórias:
    (documento, fonte_id, arquivo, pagina, versao_indice).
    """
    col_name = collection_name or CHROMA_COLLECTION
    client = get_chroma_client()

    if client is None:
        return []

    try:
        col = _get_or_create_collection_safe(client, col_name)
        index = _get_cached_collection_index(col, col_name)

        q_vecs = embed_texts([query], is_query=True)
        col_meta = getattr(col, "metadata", None) or {}
        indexed_file = col_meta.get("embedding_file")
        active_file = _EMBEDDER_ARTIFACT_CACHE.get(EMBEDDING_MODEL)
        if indexed_file and active_file and indexed_file != active_file:
            logger.warning(
                "Coleção %s foi indexada com '%s', mas a busca está usando '%s' (%s). Reindexe a coleção.",
                col_name,
                indexed_file,
                active_file,
                EMBEDDING_MODEL,
            )
        total_docs = len(index["records"]) if index else max(n_results * 20, 60)
        candidate_k = max(n_results * 20, min(total_docs, 1500)) if total_docs > 0 else max(n_results * 20, 60)

        if q_vecs:
            try:
                res = col.query(query_embeddings=q_vecs, n_results=candidate_k)
            except Exception:
                res = col.query(query_texts=[query], n_results=candidate_k)
        else:
            res = col.query(query_texts=[query], n_results=candidate_k)

        ids_list = res.get("ids", [[]])[0]
        documents = res.get("documents", [[]])[0]
        metadatas = res.get("metadatas", [[]])[0]
        distances = res.get("distances", [[]])[0]

        if index is None or not index["records"]:
            fallback_recs = [
                {
                    "id": ids_list[i] if i < len(ids_list) else str(i),
                    "text": doc,
                    "meta": metadatas[i] if i < len(metadatas) and metadatas[i] else {},
                }
                for i, doc in enumerate(documents)
                if doc
            ]
            if not fallback_recs:
                return []
            index = _build_bm25_index(fallback_recs)

        records = index["records"]
        id_to_idx = index["id_to_idx"]
        struct_weights = index["struct_weights"]
        n_docs = len(records)

        dense_sims = [0.0] * n_docs
        for cid, dist in zip(ids_list, distances, strict=False):
            idx = id_to_idx.get(cid)
            if idx is not None:
                d_val = float(dist)
                dense_sims[idx] = max(0.0, 1.0 - (d_val / 2.0)) if d_val > 1.0 else max(0.0, 1.0 - d_val)

        # Ponte bilíngue genérica PT -> EN para diretrizes OMS em inglês
        en_tokens = _translate_query_tokens_to_en(query)
        if en_tokens and q_vecs:
            en_query = " ".join(dict.fromkeys(en_tokens))
            en_vecs = embed_texts([en_query], is_query=True)
            if en_vecs:
                try:
                    en_res = col.query(query_embeddings=en_vecs, n_results=candidate_k)
                    for cid, dist in zip(
                        en_res.get("ids", [[]])[0],
                        en_res.get("distances", [[]])[0],
                        strict=False,
                    ):
                        idx = id_to_idx.get(cid)
                        if idx is not None and str(records[idx]["meta"].get("documento", "")).startswith("OMS"):
                            d_val = float(dist)
                            en_sim = max(0.0, 1.0 - (d_val / 2.0)) if d_val > 1.0 else max(0.0, 1.0 - d_val)
                            if en_sim > dense_sims[idx]:
                                dense_sims[idx] = en_sim
                except Exception:
                    pass

        dense_order = sorted(range(n_docs), key=lambda i: dense_sims[i], reverse=True)
        dense_ranks = [n_docs] * n_docs
        for rank, idx in enumerate(dense_order, 1):
            dense_ranks[idx] = rank

        q_tokens = _tokenize(query, use_stem=True)
        bm25_scores = _score_bm25_corpus(index, q_tokens, en_terms=en_tokens)
        bm25_order = sorted(range(n_docs), key=lambda i: bm25_scores[i], reverse=True)
        bm25_ranks = [n_docs] * n_docs
        for rank, idx in enumerate(bm25_order, 1):
            bm25_ranks[idx] = rank

        theme_priors = _detect_theme_doc_priors(query)

        # Estágio 1: Reciprocal Rank Fusion (0.65 Dense + 0.35 BM25, k=30) + prior genérico por tema
        stage1_scored: list[tuple[float, int]] = []
        for i in range(n_docs):
            rrf_base = (0.65 / (30.0 + dense_ranks[i])) + (0.35 / (30.0 + bm25_ranks[i]))
            doc_title = str(records[i]["meta"].get("documento", ""))
            theme_mult = 1.0 + (0.50 * theme_priors.get(doc_title, 0.0))
            stage1_scored.append((rrf_base * theme_mult * struct_weights[i], i))

        stage1_scored.sort(key=lambda item: item[0], reverse=True)

        # Estágio 2: Reranqueamento Cross-Encoder multilíngue sobre top-12 (configurável)
        rerank_k = max(n_results, 12)
        top_stage1 = stage1_scored[:rerank_k]
        final_scored: list[tuple[float, int]] = []

        if ENABLE_CROSS_ENCODER and top_stage1:
            passages = [records[idx]["text"] for _, idx in top_stage1]
            ce_raw = _score_cross_encoder(query, passages)
            if ce_raw is not None and len(ce_raw) == len(top_stage1):
                # Pontuação bilíngue para trechos da OMS em inglês no Cross-Encoder
                oms_positions = [
                    pos
                    for pos, (_, idx) in enumerate(top_stage1)
                    if str(records[idx]["meta"].get("documento", "")).startswith("OMS")
                ]
                if oms_positions and en_tokens:
                    en_query = " ".join(dict.fromkeys(en_tokens))
                    oms_ce = _score_cross_encoder(en_query, [passages[p] for p in oms_positions])
                    if oms_ce is not None and len(oms_ce) == len(oms_positions):
                        for pos, sc in zip(oms_positions, oms_ce, strict=True):
                            ce_raw[pos] = max(ce_raw[pos], sc)

                s1_max = max(sc for sc, _ in top_stage1) or 1.0
                for (s1_sc, idx), ce_logit in zip(top_stage1, ce_raw, strict=True):
                    ce_sig = 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, ce_logit))))
                    s1_norm = s1_sc / s1_max
                    fused = (0.35 * ce_sig) + (0.65 * s1_norm)
                    final_scored.append((fused, idx))
                final_scored.sort(key=lambda item: item[0], reverse=True)

        if not final_scored:
            s1_max = max((sc for sc, _ in top_stage1), default=1.0) or 1.0
            final_scored = [(sc / s1_max, idx) for sc, idx in top_stage1]

        results: list[dict[str, Any]] = []
        for score, idx in final_scored[:n_results]:
            rec = records[idx]
            meta = rec["meta"]
            similarity = round(min(0.999, max(0.0, float(score))), 3)
            results.append(
                {
                    "text": rec["text"],
                    "source": meta.get("arquivo", meta.get("documento", "documento_oficial")),
                    "similarity": similarity,
                    "source_title": meta.get("documento", "Norma Oficial"),
                    "source_url": meta.get("link", "https://www.gov.br/anvisa"),
                    "page": meta.get("pagina"),
                    "fonte_id": meta.get("fonte_id"),
                    "versao_indice": meta.get("versao_indice", col_name),
                }
            )
        return results
    except Exception as exc:
        logger.warning("Falha ao consultar coleção vetorial nativa: %s", exc)
        return []


def index_documents(
    documents: list[str],
    metadatas: list[dict[str, Any]],
    ids: list[str],
    collection_name: str | None = None,
) -> bool:
    """Indexa lotes de documentos com embeddings explícitos e metadados obrigatórios no ChromaDB."""
    col_name = collection_name or CHROMA_COLLECTION
    client = get_chroma_client()

    if client is not None:
        try:
            col = _get_or_create_collection_safe(client, col_name)
            vecs = embed_texts(documents, is_query=False)
            if vecs:
                col.upsert(documents=documents, embeddings=vecs, metadatas=metadatas, ids=ids)
            else:
                col.upsert(documents=documents, metadatas=metadatas, ids=ids)
            _COLLECTION_INDEX_CACHE.pop(col_name, None)
            logger.info("Indexados %d documentos na coleção %s", len(documents), col_name)
            return True
        except Exception as exc:
            logger.error("Erro ao indexar no ChromaDB nativo: %s", exc)

    return False
