# Rastreabilidade de Índices Vetoriais e Experimentos (C6 / C7)

> **Responsáveis:** **Caio Soares de Andrade (R7 — MLOps)** pela estrutura de rastreabilidade; **Davi Rodrigues (R4 — Dados)** pela ingestão dos documentos e criação dos índices; **Gustavo (R3 — Cientista de Dados)** pela condução dos experimentos e benchmarks.

---

## 1. Versionamento de Índices ChromaDB (ADR-006)

A ingestão dos documentos oficiais (Guia Alimentar, RDC 429/2020, IN 75/2020, OMS e SBD) e a criação efetiva das coleções no ChromaDB são de responsabilidade de **R4 (Engenheiro de Dados)**.

### 1.1 Padrão de Nomenclatura Aprovado
As coleções no ChromaDB devem utilizar identificadores versionados sequenciais:
- `base_conhecimento_v1`
- `base_conhecimento_v2`
- `base_conhecimento_vN`

### 1.2 Quando criar uma nova versão de índice (`vN` → `vN+1`)
Uma nova versão da coleção deve ser gerada sempre que houver alteração em qualquer um dos seguintes fatores:
1. Inclusão, substituição ou atualização de documentos oficiais na tabela `fontes_documentos`;
2. Alteração nos parâmetros de segmentação (*chunk size* inicial de `1000` caracteres ou *overlap* inicial de `150` caracteres);
3. Troca do modelo de embeddings do HuggingFace;
4. Alteração na limpeza ou normalização textual pré-indexação.

### 1.3 Metadados Obrigatórios por Trecho (Chunk)
Para viabilizar a citação obrigatória de fontes (Regra 4) e a auditoria de experimentos, cada chunk indexado no ChromaDB deve conter:
- `documento`: nome canônico da fonte (ex.: `"Guia Alimentar para a População Brasileira"`, `"IN 75/2020"`);
- `fonte_id`: referência ao registro correspondente em `fontes_documentos`;
- `arquivo`: nome do arquivo original processado;
- `pagina`: número da página ou seção de origem;
- `versao_indice`: identificador da coleção (ex.: `"base_conhecimento_v1"`).

---

## 2. Registro de Experimentos e Benchmarks (C7 — Metadata Store)

O projeto prevê três baterias principais de experimentos conduzidas por **R3 (Gustavo)**:

1. **Benchmark 1 — LLM Puro vs. RAG (Semana 2):**
   - Meta: Acerto do RAG ≥ 15 pontos percentuais acima do LLM puro; Fidelidade ≥ 90%; Recall@3 ≥ 80%; Recusa correta fora do escopo ≥ 90%.
2. **Benchmark 2 — Estratégia de Verificação A vs. B vs. C (Semana 3 — ADR-005):**
   - Mesmo conjunto de teste (~50 perguntas + ~30 rótulos), mesmo modelo, `temperature = 0`, 3 repetições.
   - **Config. A:** Sem verificador (`enable_verifier: false`).
   - **Config. B:** Verificação determinística por regras em código (sem chamada ao LLM).
   - **Config. C:** Agente verificador com LLM.
   - **Regra de decisão aprovada:** A Config. C só é adotada se apresentar **ganho ≥ 5 pontos percentuais em fidelidade** sobre B e **aumento de latência ≤ 3 segundos** sobre B.
3. **Benchmark 3 — Extração de Rótulos por OCR (Semana 4 — ADR-002):**
   - Comparativo entre **Tesseract** e **PaddleOCR** (e acionamento da reserva multimodal) em ~30 fotografias reais de rótulos.
   - Meta: Acerto na extração dos campos nutricionais ≥ 85%.

### 2.1 Como registrar uma execução experimental
Cada execução oficial de benchmark deve vincular seus resultados ao estado exato registrado em [mlops/manifests/runtime-manifest.yaml](../manifests/runtime-manifest.yaml) e na tabela `metricas_requisicao` do PostgreSQL, informando no mínimo:
- `experiment_id` e data/hora UTC;
- Hash do commit Git (`git rev-parse HEAD`);
- Nome e versão do modelo de linguagem e do modelo de embeddings;
- Versão dos prompts (`mlops/prompts/`);
- Versão do índice ChromaDB (`base_conhecimento_v1`, etc.);
- Configuração avaliada (`A`, `B` ou `C` / motor OCR).

> [!CAUTION]
> **Proibição de Dados Simulados como Resultado Experimental:** Nenhum resultado obtido com o backend ainda em modo mock (`backend-whatsapp-v0.1.0`) pode ser registrado como evidência de benchmark dos modelos ou do verificador.

---

## 3. Ferramentas do benchmark (`mlops/experiments/benchmark/`)

> **Status:** `IMPLEMENTADO` (ferramentas) em 14/11/2026. **Resultados oficiais em 05/12/2026** (seção 4).

Só biblioteca padrão do Python (sem dependências). Rodar de dentro de `mlops/experiments/`:

```bash
# 1. Validar o conjunto de teste exportado da planilha (CSV, vírgula ou ponto e vírgula)
python -m benchmark.testset testset/conjunto_de_teste.csv --strict

# 2. Executar contra a API (A/B/C, 3 repetições, como no ADR-005)
python -m benchmark.run --testset testset/conjunto_de_teste.csv --configs A B C --reps 3 --api http://127.0.0.1:8000

# 3. Corrigir results/<experimento>/correcao.csv (colunas correct, claims_total, claims_supported, refused)

# 4. Calcular métricas e a decisão C x B
python -m benchmark.metrics results/<experimento>/correcao.csv

# Testes das ferramentas
python -m unittest discover -s tests -t .
```

| Arquivo | Função |
|---|---|
| `benchmark/testset.py` | Valida colunas, IDs, prefixos A–G, quantidade por categoria e linhas com `Conferir na fonte = Sim` |
| `benchmark/run.py` | Gera `run.json` (commit, status do manifesto, `official`), `respostas.jsonl` e `correcao.csv` |
| `benchmark/metrics.py` | Acerto, fidelidade (afirmações sustentadas / totais), recusa correta (G), latência mediana, chamadas ao LLM e decisão `ADOTAR_C` / `MANTER_B` / `SEM_DADOS` |
| `testset/conjunto_de_teste_modelo.csv` | Cabeçalho do CSV do conjunto de teste |

**Regras de correção:**
- Célula vazia = não corrigida (fica fora da média; nunca conta como 0).
- `refused` só vale para a categoria G; o executor pré-preenche `1` quando a resposta contém "não há evidência suficiente", e o corretor confirma.
- A latência registrada é a medida no cliente (inclui rede), não o `response_time_ms` do servidor.

**Contrato com a API (`IMPLEMENTADO`):** a API recebe `verifier_mode` (`"rules"` para B, `"llm"` para C) e `modo_execucao` (`"rag"` ou `"llm_puro"`), e devolve `llm_calls` em cada resposta.

**Resultados:** pastas `results/mock_*` (backend em mock) não são versionadas. Só resultados oficiais (`run.json` com `"official": true`) entram no repositório.

### 3.1 Benchmark de extração (`benchmark/extraction.py`)

> **Status:** ferramenta `IMPLEMENTADO`; 19 fotos reais e gabaritos em [testset/gabarito_fotos/](testset/gabarito_fotos); medição do Tesseract em 05/12/2026 (seção 4).

Compara campo a campo o que cada motor de OCR leu com o gabarito digitado das fotos. Calcula o acerto (meta ≥ 85%), o recall da linha "ALÉRGICOS" (destacando falsos negativos) e o tempo mediano por foto. Protocolo das fotos, regras de digitação e formato que o pipeline de OCR deve entregar: [testset/protocolo_fotos.md](testset/protocolo_fotos.md).

```bash
python -m benchmark.extraction testset/gabarito_fotos.csv results/<experimento>/leituras.csv
```

### 3.2 Recall da recuperação (`benchmark/recall.py`)

> **Status:** ferramenta `IMPLEMENTADO` em 17/11/2026; medição final em 05/12/2026 (seção 4).

Faz cada pergunta do conjunto ao ChromaDB com a mesma função do backend (`query_knowledge_base`) e conta acerto quando um dos k primeiros trechos é do documento esperado **e** contém, literalmente, um trecho-chave de [testset/recall_gabarito.csv](testset/recall_gabarito.csv). Meta: ≥ 80% no top 3. Erro de conexão interrompe a medição em vez de contar como "não recuperou".

```bash
python -m benchmark.recall --validar                                  # confere o gabarito contra data/fontes_rag
python -m benchmark.recall --k 3 --collection base_conhecimento_v1    # mede (ChromaDB no ar)
```

### 3.3 Conjunto de validação (`testset/conjunto_validacao.csv`)

> **Status:** `IMPLEMENTADO` em 22/11/2026, com 25 perguntas (A 7, B 7, E 5, F 6) e gabarito de recall em [testset/recall_gabarito_validacao.csv](testset/recall_gabarito_validacao.csv).

**Por que existe:** a primeira medição da `base_conhecimento_v2` deu 100% de recall porque a busca tinha regras escritas para as perguntas do conjunto de teste (ver `docs/processo/historico_ml.md`, seção 5.4). Um conjunto só mede alguma coisa enquanto não é usado para ajustar o sistema.

| Conjunto | Para quê | Pode ajustar o sistema olhando para ele? |
|---|---|---|
| **Validação** (25 perguntas) | Testar cada mudança na busca (modelo, tamanho do trecho, pesos, regras genéricas) | **Sim**, mas só com mudanças genéricas: nada de regras ou textos tirados das perguntas ou do gabarito |
| **Teste** (50 perguntas, 30 com fonte) | Medição final e resultados do relatório | **Não.** Fica congelado |

**Como as perguntas foram feitas:** escritas com palavras diferentes das do teste (no máximo 50% de palavras em comum com qualquer pergunta do teste); parte cobre os mesmos temas e parte cobre temas novos das mesmas fontes. Os trechos-chave foram escolhidos lendo as fontes, sem olhar o que a busca recupera, e conferidos literalmente nos textos da v2. Trechos genéricos demais (que aparecem em muitas páginas) foram trocados por trechos específicos, para não inflar o recall.

```bash
python -m benchmark.recall --validar --testset testset/conjunto_validacao.csv --gabarito testset/recall_gabarito_validacao.csv
python -m benchmark.recall --k 3 --collection base_conhecimento_v2 \
    --testset testset/conjunto_validacao.csv --gabarito testset/recall_gabarito_validacao.csv
```

**Linha de base (22/11, `base_conhecimento_v2` sem as regras do teste): 28,0%** (A 57%, B 14%, E 40%, F 0%). No teste, a mesma busca dá 53,3%: a busca generaliza mal para perguntas novas, principalmente em rotulagem e OMS.

---

## 4. Resultados oficiais (05/12/2026)

API implantada na VM (`gemini-3.8-flash`, prompt v1.1, `base_conhecimento_v3` sem reranker, modelo de embeddings sem quantização). Análise completa na seção 6 do [relatório final](../../docs/relatorio/relatorio_final.md).

| Experimento | Resultado | Meta | Pasta |
|---|---|---|---|
| Recall@3 (v3) | Cego **43,8%** · teste 56,7% · validação 60,0% | ≥ 80% | medição registrada no PR #99 |
| Verificador A × B × C | Mediana A 7,3 s · B 7,4 s · C 13,1 s; fidelidade A 83,1% · B 78,1%. **C rejeitado** (+5,7 s) | C só com ≥ +5 pts e ≤ +3 s | `results/verificador_20261205/` |
| LLM puro × RAG | Acerto LLM puro **75,0%** × RAG 55,0%; recusa correta 60% × 100% | RAG ≥ LLM puro + 15 pts | `results/rag_vs_llm_puro_20261205/` |
| Extração (Tesseract) | **6,6%** dos campos, 13% dos alergênicos, 0,58 s por foto (19 fotos) | ≥ 85% | `results/ocr_tesseract_20261205/` |

A correção das respostas foi feita às cegas (`benchmark/dividir_correcao.py`, [GUIA_CORRECAO.md](GUIA_CORRECAO.md)), em 40 das 50 perguntas; método e cobertura em `results/correcao_20261205/README.md`.
