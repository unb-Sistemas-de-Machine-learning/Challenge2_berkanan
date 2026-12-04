# Relatório Final — Challenge 2 Berkanan

**Assistente de IA para leitura de rótulos nutricionais com base em fontes oficiais**

Tópicos Especiais em Engenharia de Software: Sistemas de Machine Learning — UnB, 2026/02
Equipe Berkanan: João Victor (R1/R2), Gustavo (R3, líder), Davi Rodrigues (R4), Carlos (R5), Caio Soares de Andrade (R6/R7)
Entrega: 07/12/2026

> **Estado deste documento:** rascunho em construção (issue #82). As seções marcadas com `A ESCREVER` são de responsabilidade do integrante indicado. Todo número citado aponta para a evidência no repositório. Os status seguem a convenção do projeto: `IMPLEMENTADO`, `SIMULADO`, `PENDENTE`.

---

## Sumário

1. [Problema e escopo](#1-problema-e-escopo)
2. [Arquitetura e decisões](#2-arquitetura-e-decisões)
3. [Dados e fontes](#3-dados-e-fontes)
4. [Aplicação](#4-aplicação)
5. [Infraestrutura e MLOps](#5-infraestrutura-e-mlops)
6. [Avaliação](#6-avaliação)
7. [Processo de Machine Learning](#7-processo-de-machine-learning)
8. [Limitações e próximos passos](#8-limitações-e-próximos-passos)

---

## 1. Problema e escopo

### 1.1 Problema

Consumidores escolhem alimentos a partir de rótulos difíceis de interpretar, de apelos de marketing e de conteúdo de redes sociais. A informação confiável existe, no Guia Alimentar para a População Brasileira, nas normas da ANVISA e nas diretrizes da OMS, mas está em documentos longos que ninguém consulta no momento da compra. Desde a RDC 429/2020, os rótulos têm a rotulagem nutricional frontal ("lupa"), mas ela cobre apenas três nutrientes e não explica o restante da tabela, os alergênicos ou como comparar dois produtos.

### 1.2 Pergunta essencial

> *"Como a inteligência artificial pode usar os rótulos de produtos e fontes oficiais para ajudar a orientar os consumidores brasileiros a escolher opções mais saudáveis na sua alimentação de forma rápida e confiável?"* (aprovada em 12/11/2026)

**Público-alvo:** consumidor adulto no supermercado, usando o navegador do celular. O grupo de maior risco considerado é o de pessoas com diabetes ou hipertensão.

Cada termo da pergunta virou uma métrica de avaliação (seção 6): **"confiável"** virou acerto, fidelidade às fontes e recusa correta; **"rápida"** virou tempo de resposta; **"orientar"** virou a avaliação com usuários.

### 1.3 Escopo

| O sistema faz | O sistema não faz |
|---|---|
| Lê a foto da tabela nutricional e explica valor energético, nutrientes, %VD e grau de processamento | Diagnóstico médico, prescrição de dieta ou dose de medicamento |
| Calcula, por código, se o produto é "ALTO EM" açúcares adicionados, gorduras saturadas ou sódio (IN 75/2020, Anexos XV e XVI) | Plano alimentar individual (orienta procurar nutricionista) |
| Avisa sobre alergênicos declarados, **sempre pedindo conferência na embalagem** | Afirmar que um produto é "livre de alergênicos" |
| Compara dois produtos na mesma base (100 g ou 100 ml) | Recomendar marcas |
| Responde dúvidas citando a fonte oficial, ou responde *"não há evidência suficiente"* | Transgênicos (símbolo "T"), código de barras, atividade física |
| Emite avisos para quem informa ter diabetes ou hipertensão | |

### 1.4 Regras de segurança aprovadas

1. **O LLM não calcula.** Todo número nutricional vem do rótulo confirmado pelo usuário ou do PostgreSQL, por código determinístico.
2. **Citação obrigatória.** Toda afirmação se apoia em trecho recuperado das fontes; sem evidência, a resposta é *"não há evidência suficiente"*.
3. **No máximo 1 a 2 chamadas ao LLM por resposta.** O coordenador decide o caminho por regras, sem LLM.
4. **Confirmação obrigatória** de todo dado lido da foto antes da análise.
5. **Nunca afirmar "livre de alergênicos".**
6. **Privacidade (LGPD):** fotos e perfil de saúde não são armazenados; o monitoramento usa só métricas agregadas.

---

## 2. Arquitetura e decisões

### 2.1. Visão geral da arquitetura

A arquitetura do Berkanan Challenge 2 evoluiu para um modelo híbrido, no qual o processamento determinístico é responsável pela extração, validação e classificação dos dados, enquanto os modelos de linguagem são utilizados para produzir explicações fundamentadas em fontes oficiais.

O fluxo principal da aplicação é:

**Foto → OCR → confirmação dos dados → coordenador por regras → agentes especializados → verificador → resposta.**

O processamento ocorre da seguinte maneira:

1. **Captura da imagem:** o usuário fotografa o rótulo nutricional pelo navegador, em uma interface Mobile First. O cliente realiza a compressão da imagem antes do envio.
2. **OCR e extração:** o backend utiliza pré-processamento com OpenCV e OCR tradicional para extrair os campos nutricionais e a declaração de alergênicos.
3. **Confirmação:** o usuário revisa e confirma os valores extraídos, incluindo a categoria do produto, antes da análise.
4. **Coordenador por regras:** implementado com LangGraph, identifica o tipo de solicitação e encaminha o fluxo sem utilizar LLM para decidir o roteamento.
5. **Agentes especializados:** o agente nutricional executa as regras de classificação e análise; o agente de comparação compara produtos com dados compatíveis; o agente verificador avalia a consistência da resposta, conforme a configuração.
6. **Recuperação de conhecimento:** o RAG consulta o ChromaDB para recuperar trechos de documentos oficiais. O PostgreSQL fornece os dados estruturados, os limites normativos e as informações utilizadas nos cálculos.
7. **Geração e verificação:** o LLM produz explicações com base nos dados confirmados e nas evidências recuperadas. O verificador aplica as verificações configuradas.
8. **Resposta:** a API retorna a classificação, a explicação, os avisos e as referências utilizadas.

#### Diagrama do fluxo

```mermaid
flowchart TD
    A["Usuário fotografa o rótulo"] --> B["Compressão da imagem"]
    B --> C["FastAPI"]
    C --> D["OpenCV + OCR tradicional"]
    D --> E["Extração e validação dos campos"]
    E --> F["Confirmação pelo usuário"]
    F --> G["Coordenador por regras - LangGraph"]

    G -->|ocr_analysis / qa| H["Agente nutricional"]
    G -->|comparison| I["Agente de comparação"]

    H --> J["Regras determinísticas"]
    I --> K["Comparação de dados compatíveis"]

    J --> L[("PostgreSQL")]
    K --> L

    H --> M[("ChromaDB - RAG")]
    I --> M

    L --> N["Contexto e dados confirmados"]
    M --> N
    N --> O["LLM - geração da explicação"]
    O --> P["Agente verificador"]
    P --> Q["Resposta estruturada pela API"]
```

O PostgreSQL e o ChromaDB possuem responsabilidades distintas: o primeiro é a fonte dos valores estruturados e dos limites utilizados nos cálculos; o segundo fornece evidências documentais para fundamentar as explicações. Essa separação evita que o LLM seja utilizado como fonte de dados numéricos ou como substituto das regras normativas.

### 2.2. Evolução arquitetural: a virada de 11/11

Um dos principais marcos do desenvolvimento ocorreu em **11/11**, quando houve uma mudança na concepção do papel do LLM dentro do sistema.

Na abordagem inicial, o modelo de linguagem ocupava uma posição central no processamento, sendo considerado para interpretar informações e conduzir a análise. Durante a evolução do projeto, essa abordagem foi revista em favor de uma arquitetura mais previsível, verificável e econômica.

A partir dessa mudança, estabeleceu-se a seguinte premissa:

**O LLM deixa de ser o centro da arquitetura. OCR e regras determinísticas passam a executar primeiro o processamento; o LLM fica responsável por explicar os resultados, utilizando evidências recuperadas de fontes oficiais.**

Essa mudança trouxe quatro consequências:

- **Extração antes da interpretação:** os dados nutricionais devem ser obtidos do rótulo por OCR e confirmados pelo usuário.
- **Classificação por código:** os limites nutricionais e as regras regulatórias são aplicados deterministicamente, sem delegar os cálculos ao modelo.
- **Explicação fundamentada:** o LLM utiliza os dados confirmados e o contexto recuperado pelo RAG, sem inventar valores ou referências.
- **Redução de custo e latência:** o coordenador não utiliza chamadas ao LLM, e o número de chamadas por resposta é limitado a duas.

A arquitetura passou, portanto, a separar claramente a responsabilidade de calcular, recuperar evidências, explicar e verificar.

### 2.3. Decisões específicas do Anexo XVI — Issue #21

Outra decisão importante foi o tratamento das exceções previstas no Anexo XVI da IN 75/2020, discutido na [issue #21](https://github.com/unb-Sistemas-de-Machine-learning/Challenge2_berkanan/issues/21).

Foi aprovada a **opção A**, que estabelece que o sistema deve continuar comparando os valores nutricionais com os limites do Anexo XV, mas não deve declarar indevidamente que o produto possui o selo ALTO EM quando estiver abrangido pelas exceções do Anexo XVI.

A implementação segue os seguintes critérios:

- A categoria do produto é informada pelo usuário na tela de confirmação, em vez de ser inferida automaticamente pelo nome extraído pelo OCR.
- Para os itens 7 a 18 do Anexo XVI, o sistema não declara ALTO EM.
- Para os itens 1 a 6, a regra padrão também é não declarar ALTO EM, apresentando um aviso sobre a possibilidade de ingredientes adicionados alterarem o nutriente.
- O sistema não tenta decidir automaticamente se um ingrediente altera significativamente o nutriente, pois isso exigiria uma análise adicional da composição e dos ingredientes.
- Os valores nutricionais continuam sendo apresentados e comparados aos limites, pois são relevantes para a compreensão da composição do produto.

A opção B, que consistia em ignorar as exceções e apresentar apenas um aviso genérico, foi descartada por permitir classificações incompatíveis com a norma.

A decisão foi implementada no [PR #45](https://github.com/unb-Sistemas-de-Machine-learning/Challenge2_berkanan/pull/45). Posteriormente, os ajustes das issues #50 e #51 foram incorporados ao trabalho do [PR #84](https://github.com/unb-Sistemas-de-Machine-learning/Challenge2_berkanan/pull/84), incluindo o tratamento de categorias inválidas, o uso da regra geral do Anexo XV como fallback e a propagação dos avisos normativos ao agente nutricional.

### 2.4. ADRs — decisões, alternativas e evolução

Os Architecture Decision Records (ADRs) documentam as decisões técnicas que orientaram a arquitetura, registrando as alternativas consideradas, os critérios de escolha e as alterações realizadas durante o desenvolvimento.

| ADR | Decisão adotada | Alternativa descartada ou evitada | Evolução durante o projeto |
|---|---|---|---|
| **ADR-001 — Armazenamento híbrido e fontes de conhecimento** | PostgreSQL para dados estruturados, limites, produtos e métricas; ChromaDB para documentos oficiais e recuperação por RAG. | Utilizar uma única tecnologia para armazenar tanto dados estruturados quanto documentos vetoriais. | Foram incorporadas RDC 727/2022 e Lei 10.674/2003. As diretrizes da OMS passaram a ser organizadas em registros separados para açúcares e sódio. |
| **ADR-002 — Extração de rótulos nutricionais** | Pipeline com compressão no cliente, OpenCV, OCR tradicional, regras determinísticas, validação e confirmação pelo usuário. | Utilizar o LLM multimodal como mecanismo principal de extração ou confiar diretamente nos valores identificados pelo OCR sem confirmação. | A arquitetura passou a priorizar OCR tradicional, mantendo o LLM multimodal como fallback. A escolha definitiva entre Tesseract e PaddleOCR continua dependente do benchmark. |
| **ADR-003 — Backend centralizado** | Python com FastAPI centraliza validação, processamento, agentes, consultas às bases e respostas estruturadas. | Transferir o processamento pesado e as regras de negócio para o cliente móvel. | O frontend ficou responsável principalmente pela captura, compressão das imagens e apresentação dos resultados, enquanto o processamento permaneceu no servidor. |
| **ADR-004 — Orquestração dos agentes e contrato da API** | LangGraph com coordenador determinístico por regras, encaminhando cada solicitação ao agente correspondente. | Utilizar um LLM para decidir qual agente deve ser executado. | O coordenador foi implementado. O contrato passou a incluir `verifier_mode` (`rules` ou `llm`) e os modos de execução `rag` e `llm_puro`. Foi mantido o limite de duas chamadas ao LLM por resposta. |
| **ADR-005 — Estratégia de verificação das respostas** | Avaliar três configurações: A (sem verificador), B (regras) e C (verificador com LLM). | Adotar automaticamente um verificador com LLM sem demonstrar ganho de qualidade que justifique a latência e o custo adicionais. | O verificador por regras foi implementado, mas a escolha definitiva entre B e C permanece condicionada ao benchmark: C exige ganho de pelo menos 5 pontos percentuais de fidelidade e acréscimo máximo de 3 segundos. |
| **ADR-006 — Versionamento e ciclo de vida MLOps** | Versionar modelos, prompts, configurações de inferência, bases vetoriais e parâmetros de recuperação por Git e manifestos estruturados. | Introduzir infraestrutura adicional de rastreamento não aprovada ou manter experimentos e configurações sem versionamento. | Foram registradas versões da base de conhecimento e resultados de experimentos. O recall observado de 13% na configuração avaliada motivou novas avaliações. Embeddings e tamanho dos chunks continuam pendentes de definição. |
| **ADR-007 — Integração e entrega contínuas** | GitHub Actions, testes automatizados, validação de containers e proteção da branch `main`. | Realizar integrações sem verificações automatizadas ou permitir merges que contornem as aprovações. | Foram formalizados CI obrigatório, pelo menos uma aprovação e merge commit como estratégia de integração. |
| **ADR-008 — Monitoramento e observabilidade** | Logs e métricas armazenadas no PostgreSQL, com um registro por requisição na tabela `metricas_requisicao`. | Implantar Prometheus e uma infraestrutura adicional de monitoramento como requisito obrigatório. | Foram consolidadas métricas de latência, falhas de OCR, chamadas ao LLM e dados para benchmarks. Grafana ficou como possibilidade futura, sem integrar a solução obrigatória. Também foram reforçadas as regras de segurança para informações de alergênicos. |
| **ADR-009 — Implantação na Azure para validação Mobile First** | Proposta de infraestrutura híbrida enxuta com VM Linux, Docker Compose, Caddy, FastAPI, PostgreSQL, ChromaDB e frontend no Azure Static Web Apps. | Introduzir Kubernetes/AKS ou serviços PaaS que comprometam a persistência local do ChromaDB, além de infraestrutura mais cara e complexa. | A proposta evoluiu para incluir HTTPS, domínio próprio, deploy controlado, rollback, restrição de acesso SSH, proteção de segredos e controle de custos. Permanece proposta, pendente de validação formal. |

### 2.5. Síntese das decisões

A evolução das decisões arquiteturais consolidou três princípios fundamentais:

1. **Determinismo:** cálculos, limites normativos, roteamento e validação devem ser realizados por código e dados estruturados.
2. **Rastreabilidade:** respostas explicativas devem estar fundamentadas em documentos oficiais recuperados pelo RAG, com versões de dados, modelos e prompts identificáveis.
3. **Eficiência e segurança:** o LLM deve ser utilizado somente quando necessário, respeitando limites de chamadas, critérios de verificação e avisos normativos.

As decisões também estabelecem uma distinção entre funcionalidades implementadas e escolhas ainda dependentes de avaliação. A escolha do OCR, do verificador definitivo, dos embeddings e de alguns parâmetros de recuperação permanece condicionada aos respectivos benchmarks. A ADR-009 também permanece proposta, e não deve ser apresentada como decisão formalmente aprovada.

Dessa forma, a arquitetura final não depende de um único modelo de linguagem para executar todo o processo: ela combina regras determinísticas, agentes especializados, recuperação documental e geração de explicações, mantendo o controle dos dados e das decisões normativas no backend.

## 3. Dados e fontes

> `A ESCREVER` — **Davi (R4).** Fontes oficiais usadas e por quê; carga da TACO (597 alimentos, regra de valor ausente ≠ 0) e dos limites da IN 75; evolução da base de conhecimento (v1 → v2 → v3: extração do HTML oficial, modelo de embeddings, tamanho do trecho); checagens de consistência (#23, #55) e o caso da linha 368 da TACO, em que o erro está na própria tabela oficial; regras de extração do OCR.

---

## 4. Aplicação

> `A ESCREVER` — **Carlos (R5).** API (`POST /api/analyze`, contrato com `confirmed_data` e `comparison_data`, #72); agente nutricional (RAG + classificação determinística); verificador por LLM (configuração C); integração do OCR; app web Mobile First (telas, confirmação dos dados lidos, compressão da foto no celular). Prints das telas.

---

## 5. Infraestrutura e MLOps

### 5.1 Containerização e otimização de imagem (`IMPLEMENTADO`)

- **Orquestração isolada:** `compose.yaml` (desenvolvimento local) e [`infra/azure/compose.prod.yaml`](../../infra/azure/compose.prod.yaml) (produção/staging) executam `backend`, `postgres` (`postgres:16.4-alpine`), `chromadb` (`chromadb/chroma:0.5.20`) e `caddy` (`caddy:2.8.4-alpine` em staging) na rede privada `berkanan_internal`, com *healthchecks* nativos.
- **Imagem CPU-only enxuta ([`backend/Dockerfile`](../../backend/Dockerfile), PR #46 e PR #75):** base `python:3.12.7-slim-bookworm` rodando sem privilégios de root (`appuser`, UID `10001`). A fixação da wheel CPU-only do PyTorch reduziu a imagem de **10,6 GB para 3,71 GB** (`-65%`). No build de produção, `intfloat/multilingual-e5-base` é pré-baixado e `RERANKER_MODEL=""` evita embutir o cross-encoder desativado na VM.

### 5.2 CI/CD e guardiões automáticos (`.github/workflows/`)

O repositório opera com **8 workflows** declarados em `.github/workflows/` (`IMPLEMENTADO` no backend/MLOps; entrega contínua do frontend `PENDENTE` do código React/Vite por R5):

| Workflow | Escopo e validação | Referência |
|---|---|---|
| `ci.yml` | Baseline imutável, testes unitários Python, validação dos Compose e job fullstack/frontend | PR #46, PR #81 |
| `lint.yml` | Ruff, ShellCheck (`-S warning`) e `yamllint --strict` | PR #70 |
| `mlops-governance.yml` | Valida `runtime-manifest.yaml`, transição de status em `mlops/prompts/` e alertas de *testset* congelado | PR #69 |
| `security-and-migrations.yml` | Aplica `migrations/migrate.sh` (`SEED=1`) 2× seguidas em PostgreSQL 16.4 real, testa `vw_*` e escaneia segredos/LGPD no `HEAD` e histórico `git log -p` | PR #74 |
| `publish-ghcr.yml` e `deploy-azure.yml` | Publica imagem CPU-only no GHCR (`:prod` e `:<sha>`) e faz deploy SSH manual na VM (`workflow_dispatch`, ADR-009) resolvendo a tag pelo último commit em `backend/`, com rollback automático para `PREV_SHA` | PR #46, PR #71 |
| `deploy-frontend.yml` | Build e publicação automática na `main` para Azure Static Web Apps (`Free`), aguardando `frontend/package.json` e secret `AZURE_STATIC_WEB_APPS_API_TOKEN` (`PENDENTE`) | PR #81 |
| `export-metrics.yml` | Exportação sob demanda (CSV/JSON) de `metricas_requisicao` e views `vw_*` da VM Azure | PR #68 |

### 5.3 Implantação na Azure, HTTPS e FinOps (`IMPLEMENTADO` para a API)

- **VM de staging e preservação do Desafio 1 (PR #80, ADR-009):** reaproveitada a VM `berkanan` (`Standard_B2als_v2`, 2 vCPUs `AMD EPYC 7763`, `3,8 GiB` RAM + `2 GiB` swap, disco `29 GB` em `northcentralus`), preservando integralmente os volumes do Desafio 1 e mantendo **12 GB livres** (`59%` de uso). Os 4 containers consomem **~1,01 GiB de RAM** em repouso (`backend` `829,5 MiB`, `chromadb` `146,9 MiB`, `postgres` `19,94 MiB`, `caddy` `14,66 MiB`).
- **HTTPS, borda e NSG (#57):** proxy reverso Caddy `2.8.4-alpine` em `https://berkanan-challenge-2.duckdns.org` com redirecionamento `HTTP → HTTPS (308)`, certificado Let's Encrypt automático, cabeçalhos de segurança (`HSTS`, `nosniff`, `DENY`, `no-referrer`), CORS e teto de payload `512 KB` (`CADDY_MAX_BODY_SIZE`, suportando uploads JPEG de até `300 KB` conforme ADR-002). O NSG expõe apenas `80`, `443` e `22`, bloqueando externamente `5432`, `8000`, `8001` e `2019`.
- **FinOps (*Azure for Students*):** VM desligada (*Deallocate*) fora das janelas de teste/avaliação, meta de Budget Alert em US$ 20 (#58) e remoção completa planejada após `07/12/2026` (#60).

### 5.4 Versionamento MLOps e monitoramento (ADR-006 e ADR-008)

- **Artefatos versionados (`IMPLEMENTADO`; congelamento final `PENDENTE` em #60):** [`mlops/manifests/runtime-manifest.yaml`](../../mlops/manifests/runtime-manifest.yaml) registra baseline, parâmetros de chunking (`800/150`), coleção ativa (`base_conhecimento_v3`, `1.208` trechos) e limiares de qualidade; os prompts do `nutritional_agent` e `verifier_agent_llm` estão extraídos e versionados como `v1.0` (`EM_BENCHMARK`) em [`mlops/prompts/`](../../mlops/prompts/) (PR #61). A remoção dos campos `not_configured` no manifesto aguarda os fechamentos de `#16`, `#22` e `#24`.
- **Monitoramento sem Prometheus (`IMPLEMENTADO`, ADR-008):** cada requisição ao backend grava linha de telemetria (sem `image_base64` nem identificadores pessoais, em conformidade com a LGPD) na tabela `metricas_requisicao` do PostgreSQL, agregada por 5 views analíticas `vw_*` ([`migrations/004_metricas.sql`](../../migrations/004_metricas.sql), #7). A exportação final das evidências SQL via `export-metrics.yml` (#68) integra a entrega de `#60`.

---

## 6. Avaliação

### 6.1 Como avaliamos

- **Conjunto de teste:** 50 perguntas em 7 categorias (Guia Alimentar 10, rotulagem 10, cálculo do ALTO EM 8, comparação 6, alergênicos 5, saúde/OMS 5, fora do escopo 6), com gabarito conferido nas fontes oficiais (`mlops/experiments/testset/`). Ele é usado **só para a medição final**, nunca para ajustar o sistema.
- **Conjunto de validação:** 25 perguntas novas, com palavras diferentes das do teste, onde os ajustes da busca são testados (PR #42).
- **Conjunto cego:** 16 perguntas escritas sem acesso ao código de busca e congeladas antes de qualquer medição (PR #78), para um número de recall que nenhuma regra pode ter visto.
- **Ferramentas:** validador dos conjuntos, executor dos benchmarks, cálculo das métricas e trava que marca como não oficial uma rodada sem LLM, com prompt sem versão ou com erros (`mlops/experiments/benchmark/`, PRs #1, #28, #63).
- **Tamanho das amostras:** com 30 a 50 perguntas, cada pergunta vale de 2 a 3,3 pontos percentuais. Diferenças pequenas são tratadas como estimativas, não como certeza.

### 6.2 As 10 métricas

| # | Métrica | Meta | Resultado | Evidência |
|---|---|---|---|---|
| 1 | Acerto das respostas (RAG × LLM puro) | RAG ≥ 15 pontos acima do LLM puro | `PENDENTE` | #17 (depende do #53) |
| 2 | Fidelidade às fontes | ≥ 90% | `PENDENTE` | #16 |
| 3 | Recall da recuperação (top 3) | ≥ 80% | Validação: 28% (v2) → 64% (v3, configuração da VM). Teste e conjunto cego: `PENDENTE` | §6.3, #54, #75 |
| 4 | Recusa correta (fora do escopo) | ≥ 90% | `PENDENTE` | #16 |
| 5 | Ganho do verificador por LLM (C × B) | C só fica com ≥ +5 pontos de fidelidade e ≤ +3 s | `PENDENTE` | #16 |
| 6 | Acerto da extração (OCR) | ≥ 85% dos campos | `PENDENTE` | #18, #24 |
| 7 | Custo e tempo da extração | Comparativo Tesseract × PaddleOCR × Gemini | `PENDENTE` | #18, #24 |
| 8 | Tempo de resposta | Mediana ≤ 10 s no 4G | `PENDENTE` | #16, #80 |
| 9 | Chamadas ao LLM por resposta | Média ≤ 2 | `PENDENTE` | #16 |
| 10 | Avaliação com usuários | Nota média ≥ 4 de 5 | `PENDENTE` | #34 |

### 6.3 Recall da recuperação

| Versão da base | Teste (30) | Validação (25) | Cego (16) |
|---|---|---|---|
| v1: modelo padrão do ChromaDB, em inglês | 13,3% | — | — |
| v2: modelo multilíngue, trechos de 500 caracteres, busca híbrida | 53,3% | 28,0% | `PENDENTE` |
| v3: `multilingual-e5-base`, BM25, roteamento por tema (configuração da VM, sem reranker) | `PENDENTE` | 64,0% | `PENDENTE` |
| v3 com reranker (não implantada, por latência) | `PENDENTE` | 68,0% | `PENDENTE` |

Fonte: `docs/processo/historico_ml.md`, seções 5.2 a 5.6. O reranker ganha 4 pontos na validação, mas na VM de 2 vCPUs leva o p95 da busca a 4,0 s, perto do timeout de 5 s, por isso ficou desligado.

### 6.4 Benchmark do verificador (A × B × C)

`PENDENTE` (#16). Configurações: A sem verificador, B por regras, C por LLM. Regra de decisão aprovada no ADR-005: C só fica se ganhar pelo menos 5 pontos de fidelidade sobre B com no máximo 3 s a mais.

### 6.5 LLM puro × RAG

`PENDENTE` (#17, depende do modo `llm_puro` na API, #53).

### 6.6 Extração do rótulo (OCR)

`PENDENTE` (#18, #24). Protocolo definido em `mlops/experiments/testset/protocolo_fotos.md`; métrica campo a campo, com destaque para o falso negativo de alergênico, que é o erro mais grave.

### 6.7 Avaliação com usuários

`PENDENTE` (#34). Cinco tarefas tiradas do conjunto de teste, nota de 1 a 5 por tarefa ("quanto a resposta foi clara e útil para decidir"), coleta anônima por Google Forms, sem dados de saúde. Sessões a partir de 02/12.

---

## 7. Processo de Machine Learning

O registro completo, com datas e evidências, está em [`docs/processo/historico_ml.md`](../processo/historico_ml.md). Esta seção resume as decisões que mudaram o projeto.

### 7.1 Ponto de partida: a crítica ao Desafio 1

No Desafio 1, um classificador de notícias (TF-IDF + Naive Bayes) treinado com 164 exemplos chegou a F1 de 0,978 em 34 exemplos de teste. A crítica do professor, correta, foi de provável sobreajuste: muitas variáveis para poucos exemplos, escolha do modelo nos mesmos dados e um teste pequeno demais para um número tão preciso. No Desafio 2, isso se traduziu em três regras: **não treinar modelo** (usar modelos pré-treinados, regras e cálculo determinístico), **usar o conjunto de teste só para medir** e **ajustar em um conjunto de validação separado**.

### 7.2 O LLM no lugar certo (11/11)

A ideia inicial apoiava quase tudo no LLM. Depois do feedback do professor, o LLM ficou só onde agrega, que é explicar com linguagem simples citando a fonte. A leitura da foto passou para OCR e regras, os números para código e banco, e o roteamento para regras. Isso reduz custo, latência e alucinação, e torna cada parte testável.

### 7.3 Avaliar antes de construir

O conjunto de teste foi escrito antes do sistema. Ao conferir o gabarito nas fontes oficiais, encontramos 15 respostas erradas ou desatualizadas, entre elas normas revogadas e o caso do queijo, que a IN 75 (Anexo XVI) exclui da lupa. Isso reforçou a regra de sempre citar a fonte: se o nosso próprio gabarito, escrito de memória, tinha erros, um LLM respondendo de memória teria os mesmos.

### 7.4 Recall: de 13% a 64%, e os cuidados no caminho

- **13% (17/11):** a base usava, sem ninguém perceber, um modelo de embeddings em inglês para textos e perguntas em português.
- **Grade de experimentos (20/11):** o tamanho do trecho precisa caber na janela do modelo de embeddings. Trocar só o modelo não resolvia.
- **100% que virou 53% (22/11):** a primeira medição da v2 deu 100%, porque a busca tinha 31 regras escritas para as próprias perguntas do teste. As regras foram removidas, e o valor real era 53%. Foi a mesma armadilha do Desafio 1, agora detectada pela própria medição.
- **Validação (22/11):** em 25 perguntas novas, o recall caiu para 28%. A busca generalizava mal.
- **v3 (30/11):** melhorias genéricas testadas só na validação levaram o recall a 64% na configuração implantada. Na revisão, encontramos palavras do roteamento que apareciam só em perguntas do teste; as mais específicas foram retiradas, e a validação não mudou.
- **Conjunto cego (30/11):** como o teste deixou de ser totalmente cego para as regras da v3, escrevemos 16 perguntas novas sem acesso ao código de busca e as congelamos antes de medir.

### 7.5 Aprendizados

1. **Medir antes de acreditar.** O recall de 13% só apareceu medindo com o conjunto inteiro.
2. **Resultado perfeito pede auditoria, não comemoração.** O 100% era contaminação pelo teste.
3. **Um resultado só vale para o conjunto em que foi medido.** O teste dizia 53%; perguntas novas diziam 28%.
4. **A qualidade do dado decide.** Uma tabela embaralhada na extração do PDF faria o sistema citar um limite errado.
5. **O LLM explica, o código calcula.**
6. **Com poucos dados, todo número é uma estimativa.**

---

## 8. Limitações e próximos passos

> Cada integrante acrescenta as limitações da sua área. Já conhecidas:

- **Conjunto de teste parcialmente visto pelas regras de busca:** parte do vocabulário geral do roteamento da v3 foi escrita conhecendo as perguntas do teste (#75). Por isso o número limpo de recall é o do conjunto cego.
- **Amostras pequenas:** 25 a 50 perguntas e 5 a 10 usuários. Os resultados são estimativas, com intervalos de confiança largos.
- **Região da VM:** a VM está nos EUA (`northcentralus`), e não no Brasil como previa o ADR-009, por reaproveitar a máquina do Desafio 1. Como o sistema não armazena fotos nem dados de saúde, o impacto para a LGPD é pequeno.
- **Reranker desligado em produção:** ganha 4 pontos de recall, mas não cabe no orçamento de latência da VM de 2 vCPUs.
- **Agente de comparação descritivo:** compara os valores, mas não aplica os limites do ALTO EM. O gabarito das perguntas de comparação espera essa indicação.
- **Modelo quantizado VNNI em CPU sem `avx512_vnni` (`#86`):** conferência na VM de staging confirmou `AMD EPYC 7763` (`SEM avx512_vnni` e `SEM avx512f`); como `backend/chroma_client.py` prioriza `onnx/model_qint8_avx512_vnni.onnx`, há desalinhamento de vetores até a troca para `onnx/model.onnx` (~1,1 GB, compatível com os `12 GB` de disco e `2,3 GiB` de RAM livres na VM) e reindexação (`FORCE_REINDEX=1`) antes de fechar `#34`.
- **Aplicação frontend e telemetria isolada do OCR (`PENDENTE`):** o pipeline CI/CD do frontend (`#81`) aguarda o código React/Vite (`#48`, `#59`) e o secret `AZURE_STATIC_WEB_APPS_API_TOKEN`; no backend, o retorno antecipado de `image_base64` (pré-confirmação do usuário) ainda não grava registro próprio em `metricas_requisicao` (`#7`).
- `PENDENTE`: OCR (#18), LLM puro × RAG (#17), conforme o que for entregue até 04/12.
