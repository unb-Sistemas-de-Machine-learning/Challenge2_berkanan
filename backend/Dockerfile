FROM python:3.12.7-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/home/appuser/.cache/huggingface \
    SENTENCE_TRANSFORMERS_HOME=/home/appuser/.cache/sentence-transformers \
    CHROMA_CACHE_DIR=/home/appuser/.cache/chroma \
    APP_ENV=development \
    HOST=0.0.0.0 \
    PORT=8000

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng tesseract-ocr-por \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --gid 10001 appgroup && \
    useradd --uid 10001 --gid appgroup --shell /usr/sbin/nologin --create-home appuser

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch && \
    pip install --no-cache-dir -r /app/requirements.txt
ARG EMBEDDING_MODEL=intfloat/multilingual-e5-base
ARG RERANKER_MODEL=cross-encoder/mmarco-mMiniLMv2-L12-H384-v1
ARG PRELOAD_MODELS=true
RUN mkdir -p /home/appuser/.cache/huggingface /home/appuser/.cache/sentence-transformers /home/appuser/.cache/chroma && \
    if [ "${PRELOAD_MODELS}" = "true" ]; then \
      (python3 -c "from huggingface_hub import hf_hub_download; hf_hub_download(repo_id='${EMBEDDING_MODEL}', filename='onnx/tokenizer.json'); hf_hub_download(repo_id='${EMBEDDING_MODEL}', filename='onnx/model.onnx')" \
       || echo "Aviso: falha no pre-download ONNX do modelo ${EMBEDDING_MODEL}; ele sera carregado sob demanda.") && \
      if [ -n "${RERANKER_MODEL}" ]; then \
        (python3 -c "from huggingface_hub import hf_hub_download; hf_hub_download(repo_id='${RERANKER_MODEL}', filename='tokenizer.json'); hf_hub_download(repo_id='${RERANKER_MODEL}', filename='onnx/model_quint8_avx2.onnx')" \
         || echo "Aviso: falha no pre-download ONNX do reranker ${RERANKER_MODEL}; ele sera carregado sob demanda."); \
      fi; \
    fi && \
    chown -R appuser:appgroup /home/appuser/.cache

COPY --chown=appuser:appgroup main.py graph.py schemas.py state.py coordinator.py comparison_agent.py verifier_agent.py nutritional_agent.py rotulagem.py database.py chroma_client.py ocr_extraction.py README.md test_api.sh /app/

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/openapi.json', timeout=3)" || exit 1

CMD ["uvicorn", "main:api", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
