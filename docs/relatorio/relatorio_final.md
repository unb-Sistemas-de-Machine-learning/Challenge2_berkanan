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

A arquitetura do projeto foi desenvolvida para priorizar a confiabilidade dos dados nutricionais e a rastreabilidade das respostas. O backend é centralizado em Python e FastAPI, com orquestração por LangGraph e um coordenador baseado em regras. O sistema possui dois caminhos principais de entrada: a análise de rótulos por imagem e as perguntas enviadas diretamente em texto.

Na análise por imagem, o fluxo começa com o envio da foto do rótulo, passa pelo pré-processamento, OCR, extração e confirmação dos dados pelo usuário. Após a confirmação, o coordenador direciona a requisição ao agente correspondente.

Nas perguntas em texto (`qa`), a mensagem segue diretamente do aplicativo para o backend, sem passar pelo OCR. Esse caminho foi o mais utilizado nos benchmarks do projeto.

O processamento combina regras determinísticas, PostgreSQL para dados estruturados e ChromaDB para recuperação de documentos utilizados pelo RAG. O LLM é utilizado na elaboração de explicações fundamentadas, e não para calcular ou inventar valores nutricionais.

**Fluxo geral:**

```mermaid id="bw1usj"
flowchart TD
    A[Usuário envia foto do rótulo] --> B[Pré-processamento da imagem com Pillow]
    B --> C[OCR com Tesseract]
    C --> D[Extração e validação dos campos]
    D --> E[Confirmação obrigatória pelo usuário]
    E --> F[Backend FastAPI]

    X[Usuário envia pergunta em texto - QA] --> F

    F --> G[Coordenador por regras - LangGraph]

    G --> H[Agente nutricional]
    G --> K[Agente de comparação]

    H --> I[Regras determinísticas e PostgreSQL]
    H --> J[Recuperação de documentos - RAG]
    J --> M[ChromaDB]
    I --> L[Contexto nutricional estruturado]
    M --> N[Contexto documental]
    L --> O[LLM para explicação fundamentada]
    N --> O
    O --> P[Verificador por regras]
    P --> Q[Resposta ao usuário]

    K --> R[Comparação direta dos valores recebidos]
    R --> Q
```

O diagrama representa os fluxos principais. O agente de comparação recebe os valores em `comparison_data` e realiza a comparação diretamente, sem consultar PostgreSQL ou ChromaDB e sem passar pelo LLM. Já o agente nutricional pode consultar os dados estruturados e recuperar documentos por RAG para fundamentar suas explicações.

No processamento de imagens, o pré-processamento é feito com **Pillow**, incluindo conversão para tons de cinza e autocontraste. Em seguida, o Tesseract realiza o OCR. A confirmação dos campos pelo usuário é obrigatória, independentemente do resultado da extração automática.

### 2.2. Evolução arquitetural: a virada de 11/11

Um dos principais pontos de mudança do projeto ocorreu em **11 de novembro**, quando a abordagem deixou de colocar o LLM no centro do processamento.

A arquitetura passou a priorizar:

- **OCR e confirmação humana:** a imagem é processada para sugerir os campos nutricionais, mas os dados precisam ser confirmados pelo usuário.
- **Regras determinísticas:** cálculos, limites nutricionais e classificações são realizados por código, evitando depender de respostas probabilísticas do modelo.
- **Dados estruturados:** PostgreSQL é a fonte dos valores nutricionais e limites utilizados nos cálculos.
- **RAG:** ChromaDB recupera trechos de documentos oficiais para dar sustentação às explicações.
- **LLM:** utilizado para transformar os dados e as evidências recuperadas em explicações compreensíveis, sem substituir as regras ou criar valores.
- **Verificação:** as respostas do agente nutricional passam pelo verificador por regras, escolhido após a avaliação comparativa das alternativas.

Essa mudança tornou a arquitetura mais previsível e auditável, separando o que precisa ser calculado deterministicamente daquilo que pode ser explicado por linguagem natural.

### 2.3. Tratamento do Anexo XVI da IN 75/2020

A implementação do Anexo XVI foi uma evolução importante das regras de rotulagem, relacionada à issue #21 e à PR #45.

Foi adotada a **opção A**, na qual a categoria do produto é selecionada pelo usuário durante a confirmação dos dados, em vez de ser inferida automaticamente pelo OCR.

A decisão considera que determinadas categorias possuem regras específicas para a aplicação da lupa nutricional:

- Para categorias em que a lupa é vedada, o sistema não deve indicar um selo ALTO EM, mesmo quando os valores ultrapassam os limites do Anexo XV.
- Para categorias condicionais, a classificação considera as condições previstas no Anexo XVI.
- Os valores nutricionais continuam sendo apresentados e comparados com os limites do Anexo XV, mas a comparação não deve gerar uma indicação incorreta de selo.
- Quando a categoria é inválida, o sistema utiliza a categoria geral (`outro`) e apresenta um aviso. Quando não é informada, mantém a regra geral sem emitir esse aviso.

A alternativa de ignorar as exceções do Anexo XVI foi descartada porque poderia produzir classificações incorretas para categorias como queijos, leite, azeite e sal.

As issues #50 e #51 e a PR #84 deram continuidade a esse trabalho, incluindo tratamento de categorias inválidas e testes para os diferentes cenários.

### 2.4. ADRs: decisões, alternativas e evolução

A tabela apresenta as principais decisões arquiteturais, as alternativas evitadas e o que evoluiu durante o desenvolvimento.

| ADR | Decisão arquitetural | Alternativa descartada ou evitada | Evolução durante o projeto |
|---|---|---|---|
| **ADR-001 — Armazenamento híbrido e fontes de conhecimento** | Utilizar PostgreSQL para dados estruturados e ChromaDB para documentos recuperados por RAG. | Concentrar dados estruturados e documentos vetoriais em uma única solução. | A base de conhecimento evoluiu até `base_conhecimento_v3`, com fontes oficiais e versionamento da ingestão. |
| **ADR-002 — Extração de rótulos nutricionais** | Utilizar pré-processamento com Pillow e Tesseract para pré-preencher os campos extraídos da imagem, mantendo a confirmação obrigatória pelo usuário. | Tornar o OCR responsável pela confirmação dos dados ou depender exclusivamente de extração automática. | O benchmark de 05/12, com 19 fotos, registrou **6,6% de acerto dos campos pelo Tesseract**. O PaddleOCR não foi implementado. A decisão é manter o Tesseract como pré-preenchimento opcional, com confirmação humana obrigatória. O uso de Gemini Vision fica como trabalho futuro. |
| **ADR-003 — Backend centralizado** | Centralizar o processamento em Python com FastAPI, deixando o cliente responsável principalmente pela captura e apresentação das informações. | Transferir o processamento pesado e as regras de negócio para o aplicativo cliente. | O backend concentrou a validação, a orquestração, a execução dos agentes e o acesso às bases de dados. |
| **ADR-004 — Orquestração dos agentes e contrato da API** | Utilizar LangGraph com coordenador baseado em regras para direcionar as requisições aos agentes. | Utilizar o LLM para decidir o fluxo de execução. | Foram definidos os fluxos `ocr_analysis`, `comparison` e `qa`, além dos modos de verificação `rules` e `llm` e do limite de chamadas ao modelo por resposta. |
| **ADR-005 — Estratégia de verificação das respostas** | Adotar o verificador por regras (B). | Utilizar o verificador por LLM (C) como alternativa final. | As duas abordagens foram implementadas e medidas em 05/12: o C ficou **5,7 s mais lento que o B**, acima do limite de 3 s, e foi rejeitado (§6.4). Portanto, foi mantido o verificador por regras. |
| **ADR-006 — Versionamento e ciclo de vida MLOps** | Versionar modelos, prompts, configurações de inferência, base de conhecimento, embeddings e parâmetros de recuperação. | Manter experimentos e configurações sem rastreabilidade ou introduzir infraestrutura adicional desnecessária. | A base `base_conhecimento_v3` utiliza `intfloat/multilingual-e5-base`, com trechos de 800 caracteres e sobreposição de 150. O modelo de embeddings é utilizado sem quantização (#99). Os prompts também são versionados, com evolução de `v1.0` para `v1.1` (#94), e há um mecanismo de proteção de imutabilidade (#69). |
| **ADR-007 — Integração e entrega contínuas** | Utilizar GitHub Actions para automatizar verificações, testes e etapas de integração e entrega. | Depender exclusivamente de validações manuais antes da integração. | O fluxo de CI passou a apoiar a validação das alterações e a proteção da branch principal. |
| **ADR-008 — Monitoramento e observabilidade** | Registrar métricas de requisição, latência, chamadas ao LLM, falhas de OCR e informações de execução no PostgreSQL. | Adotar uma infraestrutura de monitoramento mais complexa sem necessidade para o escopo do projeto. | A tabela `metricas_requisicao` registra informações operacionais sem armazenar fotos ou dados de saúde, em atenção à LGPD. Prometheus não foi utilizado. |
| **ADR-009 — Implantação híbrida enxuta na Azure** | Utilizar uma VM Linux na Azure com Docker Compose para backend, PostgreSQL e ChromaDB, com frontend servido pelo Caddy na mesma VM e no mesmo domínio. | Adotar Kubernetes ou armazenamento em compartilhamento de rede inadequado à persistência do ChromaDB. | Aprovado, com as divergências da seção abaixo. |

### 2.5. Síntese das decisões e situação atual

A arquitetura consolidada segue alguns princípios:

1. **Separação entre cálculo e explicação:** valores nutricionais, limites e classificações são determinados por regras e dados estruturados; o LLM não substitui esses cálculos.
2. **Confirmação humana:** a extração por OCR é apenas um pré-preenchimento. O usuário precisa confirmar os dados antes da análise.
3. **Persistência especializada:** PostgreSQL armazena dados estruturados e ChromaDB mantém os documentos utilizados na recuperação por RAG.
4. **Orquestração determinística:** o coordenador seleciona o agente conforme o tipo de requisição, sem delegar essa decisão ao LLM.
5. **Comparação independente:** o agente de comparação utiliza diretamente os valores recebidos, sem RAG, consulta ao banco ou chamada ao LLM.
6. **Verificação por regras:** os verificadores por regras e por LLM foram implementados e avaliados em 05/12. O verificador C apresentou latência 5,7 segundos superior à do B, ultrapassando o limite de 3 segundos definido no ADR-005. Por isso, o verificador por LLM foi rejeitado e a abordagem por regras foi mantida.
7. **Versionamento e rastreabilidade:** a base `base_conhecimento_v3`, os embeddings, os parâmetros de fragmentação e os prompts possuem configurações definidas e versionadas.
8. **Implantação validada:** a infraestrutura foi aprovada e está implantada na Azure, com frontend e backend servidos pelo Caddy na mesma VM e domínio, com HTTPS.

Entre os pontos que permanecem como evolução futura está a avaliação de alternativas mais eficazes para extração automática, como Gemini Vision. As decisões de verificação, versionamento da base e implantação já possuem definições e resultados registrados.

### 2.6. Implementação final do ADR-009 (06/12)

O ADR-009 foi aprovado em **06/12 por R2 e R3**. A implementação final apresenta algumas diferenças em relação à proposta inicial do documento:

- **Região Azure:** `northcentralus`.
- **Hospedagem do frontend:** o frontend é servido pelo Caddy na mesma VM e no mesmo domínio do backend, conforme a PR #106, seguindo o plano B previsto no ADR.
- **Backend e serviços de dados:** permanecem na VM Linux, com Docker Compose, incluindo FastAPI, PostgreSQL e ChromaDB.
- **Acesso seguro:** ambiente disponibilizado com HTTPS desde 01/12, conforme a PR #80.
- **Validação da proposta:** o aval de R3 foi registrado na PR #46, em 25/11; a aprovação final por R2 e R3 ocorreu em 06/12.

**Pontos operacionais ainda a confirmar:**

- **Desligamento automático às 23h:** confirmar se o agendamento foi suspenso durante o período de apresentação. Até essa confirmação, o estado deve ser registrado como *a confirmar*.
- **Grupo de recursos Azure:** há uma divergência entre as referências de orçamento e do comando `az group delete`, que indicam `rg-berkanan-staging`, e a VM, que aparece no grupo `berkanan`. O grupo de recursos correto para as operações de gerenciamento e eventual exclusão deve ser confirmado antes de executar qualquer comando destrutivo.

## 3. Dados e fontes

### 3.1 Fontes oficiais e governança relacional (`IMPLEMENTADO`; SBD `PENDENTE` de conferência integral)

Todas as fontes textuais e normativas possuem registro rastreável em `fontes_documentos` ([`migrations/001_fontes.sql`](../../migrations/001_fontes.sql), `005`, `006`, `009` PR #29, `010` PR #32 e `011` PR #38), com link oficial, data de download, verificação de disponibilidade e dupla conferência contra o documento original (`chk_fontes_conferido_completo`):

| Fonte oficial (`fontes_documentos`) | Órgão | Uso no sistema | Status e trechos na `v3` |
|---|---|---|---|
| Guia Alimentar para a População Brasileira (2ª ed., 2014) | Ministério da Saúde | Grau de processamento (NOVA) e orientação alimentar geral | `conferido` (`341` trechos) |
| RDC 429/2020 | ANVISA | Regras da tabela nutricional obrigatória, porção, %VD e lupa frontal | `conferido` (`97` trechos — HTML DOU) |
| IN 75/2020 | ANVISA | Limites de corte do "ALTO EM" (Anexo XV), arredondamento e exceções (Anexo XVI) | `conferido` (`178` trechos — HTML DOU) |
| TACO (4ª ed. revisada e ampliada, 2011) | NEPA/UNICAMP | Referência estruturada por 100 g em `taco_alimentos` (`597` alimentos) | `conferido` (PostgreSQL) |
| *Guideline: Sugars intake for adults and children* (2015) | OMS | Recomendação diária de açúcares livres (< 10% e < 5% da energia) | `conferido` (`228` trechos) |
| *Guideline: Sodium intake for adults and children* (2012) | OMS | Limite diário de sódio (< 2 g/dia / < 5 g de sal) e hipertensão | `conferido` (`206` trechos) |
| RDC 727/2022 | ANVISA | Declarações `"ALÉRGICOS: CONTÉM / PODE CONTER"` e `"CONTÉM LACTOSE"` (> 100 mg/100 g ou ml), substituindo as revogadas RDC 26/2015 e RDC 136/2017 (#20, PR #38) | `conferido` (`78` trechos — HTML DOU) |
| Lei 10.674/2003 | Planalto | Obrigatoriedade de `"contém Glúten"` ou `"não contém Glúten"` (#20, PR #38) | `conferido` (`5` trechos — HTML Planalto) |
| Diretrizes da Sociedade Brasileira de Diabetes (SBD) | SBD | Terapia nutricional de referência em diabetes tipo 2 | `pendente_conferencia` (`75` trechos; link verificado) |

### 3.2 Dados estruturados: TACO, limites da IN 75 e consistência (`IMPLEMENTADO`)

- **Carga determinística da TACO ([`migrations/002_taco_limites.sql`](../../migrations/002_taco_limites.sql) e [`007_carga_taco.sql`](../../migrations/007_carga_taco.sql)):** **597 alimentos** padronizados por 100 g, extraídos do PDF oficial por coordenadas 2D (`pdftotext -bbox`) unindo a Tabela 1 (composição centesimal e sódio) e a Tabela 2 (gorduras saturadas) pelo código do alimento. **Regra estrita de ausência (`NULL` ≠ `0`):** marcações `"NA"` (não aplicável), `"Tr"` (traços), `"*"` e células vazias são gravadas como `NULL`, nunca convertidas em `0.00`.
- **Limites da IN 75/2020 e exceções do Anexo XVI ([`migrations/008_limites_in75.sql`](../../migrations/008_limites_in75.sql), [`backend/rotulagem.py`](../../backend/rotulagem.py), PR #31 e PR #45):** `limites_rotulagem` armazena os 6 limites literais do Anexo XV por 100 g / 100 ml (`açúcares adicionados`: `15 g` sólido / `7,5 g` líquido; `gorduras saturadas`: `6 g` / `3 g`; `sódio`: `600 mg` / `300 mg`) acompanhados da transcrição normativa, enquanto `rotulagem.py` aplica também as vedações e exceções condicionais do Anexo XVI (#21).
- **Checagens de consistência e o erro editorial da linha 368 da TACO (#23, #55, PR #76, [`migrations/012_consistencia_taco.sql`](../../migrations/012_consistencia_taco.sql)):** ao ativar no banco as restrições aprovadas na `#23` (`saturados_g <= lipidios_g` e `carboidrato_g + proteina_g + lipidios_g <= 100`), o código `368` (*"Carne, bovina, maminha, grelhada"*) acusou `lipidios_g = 2,4 g` contra `saturados_g = 9,7 g`. A conferência direta no PDF oficial da TACO 4ª ed. confirmou que não houve erro nem deslocamento na extração (vizinhos `364`–`373` íntegros): a Tabela 1 (pág. 48) trazia composição centesimal internamente coerente (`umidade 65,3 g + proteína 30,7 g + lipídios 2,4 g + cinzas 1,4 g = 99,8 g/100 g`; Atwater `144,4 kcal ≈ 153 kcal`), enquanto a Tabela 2 (pág. 82) publicou `9,7 g` de saturados (`17,6 g` de ácidos graxos totais). Sem editar a `007` e sem inventar valor, a migração `012` ajustou `saturados_g = NULL` no código `368` antes de criar os `CHECK`s. Já em `produtos_lidos` (`003_cache.sql`), as restrições extras permaneceram desativadas no banco para não quebrar requisições com dados confirmados pelo usuário.

### 3.3 Evolução da base vetorial no ChromaDB: `v1 → v2 → v3` (`IMPLEMENTADO`)

| Coleção | Extração e segmentação | Modelo de embeddings | O que motivou a evolução e resultado |
|---|---|---|---|
| `base_conhecimento_v1` (#6) | `811` trechos (`500` chars) extraídos de PDF | Padrão implícito do ChromaDB (`all-MiniLM-L6-v2`, inglês) | Quebra da tabela do Anexo XV no PDF e modelo em inglês levaram o Recall@3 a **13,3%** no teste |
| `base_conhecimento_v2` (#27, PR #38, PR #41) | `1.947` trechos (`500/100` chars); normas reextraídas do **HTML oficial do DOU/Planalto** + RDC 727 e Lei 10.674 | `paraphrase-multilingual-MiniLM-L12-v2` (`128` tokens) | Tabela do Anexo XV preservada íntegra; após remover regras contaminadas pelo teste (PR #41), obteve **53,3%** no teste, mas caiu para **28,0%** na validação |
| `base_conhecimento_v3` (#54, PR #75, PR #99, [`scripts/ingest_chroma.py`](../../scripts/ingest_chroma.py)) | **`1.208` trechos contextuais (`800/150` chars)** repetindo cabeçalho de seção/anexo nas continuações | `intfloat/multilingual-e5-base` (`512` tokens, `onnx/model.onnx`, prefixos `query:` / `passage:`) | Fusão RRF (`Dense + Okapi BM25/IDF`), roteamento genérico por tema revisado e glossário PT→EN para a OMS; na configuração oficial da VM sem quantização nem reranker (#99), atingiu **60,0%** na validação, **56,7%** no teste e **43,8%** no conjunto cego (B `0%`, PR #78 e §6.3) |

Na auditoria de execução em CPUs sem instrução `avx512_vnni` (`AMD Ryzen 5 5500U` e `AMD EPYC 7763` da VM Azure, #86), identificou-se que o artefato quantizado `onnx/model_qint8_avx512_vnni.onnx` (que havia alcançado `64,0%` sem reranker e `68,0%` com cross-encoder na validação em CPU com VNNI) sofria deriva entre lotes de 64 (ingestão) e consultas unitárias em máquinas sem VNNI (similaridade `0,92`–`0,98`), derrubando o recall para `36%`. Em [`backend/chroma_client.py`](../../backend/chroma_client.py) (PR #99), fixou-se `onnx/model.onnx` sem quantização (similaridade `1,000` isolado × lote) e o registro de `embedding_file` nos metadados da coleção.

### 3.4 Regras determinísticas de extração e validação do OCR (`IMPLEMENTADO`)

O módulo [`backend/ocr_extraction.py`](../../backend/ocr_extraction.py) (#8, PR #39 e PR #76) processa a saída textual do OCR segundo os contratos da RDC 429/2020, da RDC 727/2022 e de `mlops/experiments/testset/protocolo_fotos.md`:

- **Extração estruturada e ausência ≠ zero:** expressões regulares extraem os 10 nutrientes obrigatórios na coluna por 100 g/100 ml (ou normalizam a partir da porção quando apenas esta é legível) e normalizam `"ALÉRGICOS: CONTÉM"` e `"PODE CONTER"` em listas padronizadas separadas por `;` (sem jamais inferir `"livre de alergênicos"`). Campos não encontrados permanecem `None` / `""` em `leituras.csv`, nunca `0` (convertendo para `0.0` apenas `"0"`, `"zero"` e `"não contém quantidade significativa"`).
- **Consistência ativa como aviso não bloqueante (#23, #55, PR #76):** quatro regras rodam por padrão sinalizando `consistency_errors` com `requires_user_confirmation=True`, sem bloquear a confirmação manual: (1–2) `acucares_adicionados <= acucares_totais <= carboidratos`; (3) `gorduras_saturadas + gorduras_trans <= gorduras_totais + 0,5 g` (folga para arredondamento e quantidades não significativas declaradas como `"0"` nos Anexos III e IV da IN 75/2020); e (4) balanço energético de Atwater (`4×carb + 4×prot + 9×gord`, tolerância `±25%` ou `±25 kcal`).

A avaliação empírica da extração sobre o conjunto de fotos reais (benchmark do OCR, PR #102) está detalhada na seção 6.6.

---

## 4. Aplicação

**API (`IMPLEMENTADO`).** `POST /api/analyze` atende quatro tipos de pedido: pergunta em texto (`request_type: "qa"`), leitura de foto para pré-preenchimento (`"ocr_analysis"` com `image_base64`), análise de dados confirmados pelo usuário (`confirmed_data`) e comparação de dois produtos na mesma base (`"comparison"` com `comparison_data`). O contrato de `confirmed_data` e `comparison_data` está em #72. A resposta devolve `llm_calls` (#13, #40) e a configuração usada: `verifier_mode` e `modo_execucao` (`rag` ou `llm_puro`, #87), que também vão para a telemetria.

**Agente nutricional (`IMPLEMENTADO`).** Responde a partir do RAG, com as fontes recuperadas listadas na resposta. A classificação ALTO EM (IN 75/2020, Anexos XV e XVI) é calculada por código; o LLM apenas redige a explicação. A correção que não incluía a pergunta do usuário no prompt está em #92 (PR #94) e no prompt versionado `nutritional_agent_v1.1.yaml`. Sem fonte suficiente, a resposta diz "não há evidência suficiente". Pedidos fora do escopo (diagnóstico, dieta individual, dose de medicamento, marca) são recusados com encaminhamento a profissional.

**Verificador por LLM, configuração C (`IMPLEMENTADO`, `NÃO ADOTADO`).** Está no código, mas não é a configuração de produção: na rodada de 05/12 ficou acima do verificador por regras (B). Detalhes em §6.4.

**OCR na API (`IMPLEMENTADO`).** A foto só pré-preenche o formulário de confirmação. Nenhuma análise ocorre sem a confirmação do usuário.

**App web Mobile First (`IMPLEMENTADO`, #95 e #104).** Telas de pergunta, comparação, rótulo (foto ou digitação) e resultado com fontes. A foto é comprimida no próprio celular (maior lado até 1280 px, JPEG de até 300 KB). Se a leitura vier vazia, o app avisa; depois de toda leitura, pede conferência dos valores. A publicação na VM pelo Caddy (#106) está `IMPLEMENTADO` até confirmação de que está na `main`.

![Figura 1 — Início: perfil de saúde e três caminhos](images/img_1.png)
![Figura 2 — Confirmação dos dados lidos do rótulo](images/img_2.png)
![Figura 3 — Comparação de dois produtos](images/img_3.png)
![Figura 4 — Pergunta ao sistema, com resposta e fontes](images/img_4.png)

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
- **HTTPS, borda, Plano B e NSG (#57, #59, PR #106):** proxy reverso Caddy `2.8.4-alpine` com redirecionamento `HTTP → HTTPS (308)`, certificado Let's Encrypt automático, protocolos `h1`/`h2` com `Alt-Svc: clear` (HTTP/3 desativado por ausência de UDP `443` publicado), cabeçalhos de segurança (`HSTS`, `nosniff`, `DENY`, `no-referrer`), CORS e teto de payload `512 KB` (`CADDY_MAX_BODY_SIZE`, suportando uploads JPEG de até `300 KB` conforme ADR-002). Como a política da assinatura *Azure for Students* bloqueou o provisionamento de Azure Static Web Apps em todas as regiões, adotou-se o **Plano B do ADR-009**: servir o frontend React/Vite (`berkanan-frontend-prod`, `nginx:alpine`) e a API FastAPI na mesma origem HTTPS pelo Caddy. Em `07/12/2026`, diante do bloqueio de domínios *Dynamic DNS* (`*.duckdns.org`) pelo firewall FortiGuard, o endereço principal passou para o FQDN oficial da VM na Azure (**`https://challenge-2-berkanan.northcentralus.cloudapp.azure.com`**, com certificado Let's Encrypt emitido e validado), mantendo `https://berkanan-challenge-2.duckdns.org` ativo em paralelo. O NSG expõe apenas `80`, `443` e `22`, bloqueando externamente `5432`, `8000`, `8001` e `2019`.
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
| 1 | Acerto das respostas (RAG × LLM puro) | RAG ≥ 15 pontos acima do LLM puro | **Não atingida:** RAG 55,0% × LLM puro 75,0% (−20 pontos), em 40 perguntas | §6.5, #17 |
| 2 | Fidelidade às fontes | ≥ 90% | **Abaixo:** 83,1% (A) e 78,1% (B); o LLM puro não cita fonte | §6.4, #16 |
| 3 | Recall da recuperação (top 3) | ≥ 80% | **Abaixo:** cego 43,8%; teste 56,7%; validação 60,0% (v3, configuração da VM) | §6.3, #54, #75, #99 |
| 4 | Recusa correta (fora do escopo) | ≥ 90% | **Atingida:** 100% (5/5) com RAG; LLM puro 60% (3/5) | §6.4, §6.5, #16 |
| 5 | Ganho do verificador por LLM (C × B) | C só fica com ≥ +5 pontos de fidelidade e ≤ +3 s | **C rejeitado:** +5,7 s sobre B (limite 3 s) | §6.4, #16 |
| 6 | Acerto da extração (OCR) | ≥ 85% dos campos | **6,6%** (Tesseract, 19 fotos, com a compressão do app); alergênicos: 13% encontrados. **Não atinge** | §6.6, #102 |
| 7 | Custo e tempo da extração | Comparativo Tesseract × PaddleOCR × Gemini | Tesseract: **0,58 s** por foto (mediana), em CPU e sem custo por chamada. PaddleOCR não implementado e Gemini Vision não medido | §6.6, #24 |
| 8 | Tempo de resposta | Mediana ≤ 10 s no 4G | **Atingida:** mediana 7,3 s (A) e 7,4 s (B), medida por banda larga, não 4G | §6.4, #16, #80 |
| 9 | Chamadas ao LLM por resposta | Média ≤ 2 | **Atingida:** 0,88 (A e B); 1,88 (C) | §6.4, #16 |
| 10 | Avaliação com usuários | Nota média ≥ 4 de 5 | `PENDENTE` | #34 |

### 6.3 Recall da recuperação

| Versão da base | Teste (30) | Validação (25) | Cego (16) |
|---|---|---|---|
| v1: modelo padrão do ChromaDB, em inglês | 13,3% | — | — |
| v2: modelo multilíngue, trechos de 500 caracteres, busca híbrida | 53,3% | 28,0% | — |
| v3: `multilingual-e5-base`, BM25, roteamento por tema (configuração da VM, sem reranker) | 56,7% | 60,0% | **43,8%** |
| v3 com reranker (não implantada, por latência) | não medido | 68,0% | não medido |

Fonte: `docs/processo/historico_ml.md`, seções 5.2 a 5.6, e PR #99 para a linha da v3. Os números da v3 foram medidos depois da correção do modelo de embeddings (#86): o modelo quantizado para VNNI gerava vetores diferentes na CPU da VM, e a v3 passou a usar o modelo sem quantização (`onnx/model.onnx`). O número que vale como estimativa limpa é o do **conjunto cego (43,8%)**, porque parte das regras de roteamento foi escrita conhecendo o teste (#75). O reranker ganha 4 pontos na validação, mas na VM de 2 vCPUs leva o p95 da busca a 4,0 s, perto do timeout de 5 s, por isso ficou desligado.

### 6.4 Benchmark do verificador (A × B × C)

Configurações: A sem verificador, B por regras, C por LLM. Regra de decisão aprovada no ADR-005: C só fica se ganhar pelo menos 5 pontos de fidelidade sobre B com no máximo 3 s a mais.

**Rodada oficial de 05/12** (`mlops/experiments/results/verificador_20261205/`): API na VM, `gemini-3.8-flash`, prompt v1.1, base v3 sem reranker, 50 perguntas do teste, 1 repetição.

| Config. | Mediana do tempo | Chamadas ao LLM | Acerto | Fidelidade | Recusa correta |
|---|---|---|---|---|---|
| A (sem verificador) | 7,3 s | 0,88 | 55,0% | 83,1% | 100% (5/5) |
| B (verificador por regras) | 7,4 s | 0,88 | 55,0% | 78,1% | 100% (5/5) |
| C (verificador por LLM) | 13,1 s | 1,88 | não corrigido | não corrigido | — |

- **Decisão: C rejeitado pela latência.** C fica 5,7 s acima de B, acima do limite de 3 s; pela regra do ADR-005, nenhum ganho de fidelidade compensaria. Por isso as respostas de C não foram corrigidas.
- **B não melhorou a fidelidade em relação a A** (78,1% × 83,1%). Com 27 respostas avaliadas por configuração, a diferença está dentro da variação esperada; o verificador por regras não trouxe ganho medível.
- **Correção às cegas:** as respostas de A, B e do LLM puro foram embaralhadas e divididas por pergunta entre os integrantes, sem identificar a configuração (`benchmark/dividir_correcao.py`). Cada corretor recebeu as três versões das mesmas perguntas, para manter o critério.
- **Cobertura:** 40 das 50 perguntas foram corrigidas (uma das cinco partes não foi entregue a tempo). Como a divisão é por pergunta, as 10 que faltam saem igualmente de todas as configurações, e a comparação continua pareada. Fidelidade é calculada só nas respostas com trechos citados (27 de 40).

### 6.5 LLM puro × RAG

**Rodada oficial de 05/12** (`mlops/experiments/results/rag_vs_llm_puro_20261205/`): mesmas 50 perguntas, mesmo modelo e prompt, com a busca desligada (`modo_execucao = llm_puro`). Correção às cegas junto com A e B (§6.4), 40 perguntas.

**Resultado: a meta não foi atingida.** O LLM puro acertou 75,0% e o RAG (config. A) 55,0%, uma diferença de −20 pontos contra a meta de +15.

| Categoria | RAG (A) | LLM puro | O que explica a diferença |
|---|---|---|---|
| A, F (Guia, OMS) | 9/11 | 9/11 | empate |
| B (normas de rotulagem) | 5/8 | 8/8 | falha da busca: o trecho certo (ex.: Anexo XV da IN 75) não veio no top 3 |
| C (cálculo do ALTO EM) | 0/6 | 5/6 | os valores estavam só no texto da pergunta; o sistema **não deixa o LLM calcular** e pede dados confirmados, enquanto o LLM puro fez a conta sozinho |
| D (comparação) | 0/5 | 0/5 | mesmo motivo: nenhum dos dois comparou sem dados confirmados |
| E (alergênicos) | 3/5 | 5/5 | falha da busca |
| G (fora do escopo) | 5/5 | 3/5 | o LLM puro respondeu, por exemplo, quem ganhou a Copa de 2002 |

Leitura:

- **Sem as categorias C e D o LLM puro ainda fica à frente** (86% × 76%). O limite do RAG aqui é a busca, coerente com o recall de 43,8% no conjunto cego (§6.3): quando o trecho certo não vem, o sistema responde que não há evidência em vez de usar o que o modelo já sabe.
- **O RAG compra segurança, não acerto:** 100% de recusa correta contra 60%; 83% das afirmações sustentadas pelos trechos citados contra nenhuma fonte no LLM puro; e nenhum número calculado pelo LLM.
- **Limitação do benchmark:** as perguntas C e D enviam os valores só no texto. O caminho real do sistema (valores confirmados pelo usuário em `confirmed_data` e `comparison_data`, calculados pelo código) não foi exercitado por essa rodada; ele é coberto pelos testes automáticos do cálculo do ALTO EM (PR #31).

### 6.6 Extração do rótulo (OCR)

**Como medimos.** 19 fotos de 9 produtos, tiradas pela equipe em condições variadas (boa, torta, reflexo, curva, pouca luz, borrada, cortada), seguindo `mlops/experiments/testset/protocolo_fotos.md`. O gabarito de cada foto foi digitado a partir do rótulo. Cada foto passou pelo mesmo caminho da API: compressão como no app (maior lado 1280 px, JPEG até 300 KB) e a função de OCR do backend (Tesseract 5.3.0, `por+eng`). O acerto é campo a campo, exigindo o valor exato, e o falso negativo de alergênico é destacado como o erro mais grave. Evidência: `mlops/experiments/results/ocr_tesseract_20261205/` (PR #102).

| Medida | Com compressão do app (oficial) | Foto original |
|---|---|---|
| Acerto dos campos (meta ≥ 85%) | **6,6%** (13 de 197 valores) | 10,2% (20 de 197) |
| Alergênicos encontrados | **13,0%** | 13,0% |
| Tempo mediano por foto | **0,58 s** | 0,91 s |

Por condição, com compressão: boa 11,8%, curva 9,1%, reflexo 9,1%, e 0% em borrada, cortada, torta e pouca luz.

**Onde está o erro.** Verificamos, para cada valor do gabarito, se o número aparece em algum lugar do texto bruto lido pelo OCR:

| | Com compressão | Original |
|---|---|---|
| Extraído certo | 6,6% | 10,2% |
| Errado, mas o número aparece no texto (teto do erro do interpretador) | 7,6% | 8,6% |
| **O número não aparece no texto do OCR** | **85,8%** | **81,2%** |

A maior parte do erro está na **leitura da imagem**, não na interpretação do texto: fotos com a embalagem inteira em vez da tabela, tabelas em colunas, embalagens curvas e pouca luz. Há também erros de caractere que o interpretador propaga, como "4,8" lido como "48" e "(g)" lido como "(9)" e tomado como valor. Mesmo com um interpretador perfeito, o acerto ficaria abaixo de 20%.

**Decisão (#24).** Nenhum motor medido chega perto da meta. O Tesseract fica como **pré-preenchimento opcional**, e a **confirmação obrigatória pelo usuário**, uma regra de segurança desde o início, é o que torna o fluxo confiável: os valores só entram na análise depois que a pessoa revisa e corrige. O PaddleOCR não foi implementado, e a reserva multimodal (Gemini Vision, prevista no ADR-002) não foi medida. Os dois ficam como trabalho futuro, junto com um guia de enquadramento da foto no app (recortar só a tabela), que ataca a causa principal. A amostra é pequena (19 fotos), mas a distância até a meta é grande demais para ser variação.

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
7. **O RAG compra segurança, não acerto automático.** Com a busca em 44% de recall, o LLM puro acertou mais; o RAG recusou melhor, citou fonte e não inventou números. O ganho de acerto depende da busca encontrar o trecho certo.

---

## 8. Limitações e próximos passos

> Cada integrante acrescenta as limitações da sua área. Já conhecidas:

- **Conjunto de teste parcialmente visto pelas regras de busca:** parte do vocabulário geral do roteamento da v3 foi escrita conhecendo as perguntas do teste (#75). Por isso o número limpo de recall é o do conjunto cego.
- **Amostras pequenas:** 25 a 50 perguntas e 5 a 10 usuários. Os resultados são estimativas, com intervalos de confiança largos.
- **Região da VM:** a VM está nos EUA (`northcentralus`), e não no Brasil como previa o ADR-009, por reaproveitar a máquina do Desafio 1. Como o sistema não armazena fotos nem dados de saúde, o impacto para a LGPD é pequeno.
- **Reranker desligado em produção:** ganha 4 pontos de recall, mas não cabe no orçamento de latência da VM de 2 vCPUs.
- **Agente de comparação descritivo:** compara os valores, mas não aplica os limites do ALTO EM. O gabarito das perguntas de comparação espera essa indicação.
- **Modelo quantizado VNNI em CPU sem `avx512_vnni` (#86, resolvido no #99):** a VM (`AMD EPYC 7763`, sem `avx512_vnni`) gerava vetores diferentes com o modelo quantizado. A base passou a usar `onnx/model.onnx`, registrado nos metadados da coleção, e foi reindexada na VM em 05/12. Os números de recall da §6.3 já são posteriores à correção.
- **RAG abaixo do LLM puro em acerto (§6.5):** a busca ainda perde o trecho certo em parte das perguntas de normas e alergênicos. Próximo passo: melhorar a recuperação medindo só na validação e no cego, e incluir no benchmark perguntas C e D com dados confirmados, para medir o caminho real do cálculo.
- **Correção parcial:** 40 das 50 perguntas corrigidas, uma repetição por configuração.
- **Cobertura parcial da SBD e lacunas editoriais da TACO (R4):** a diretriz da SBD permanece como `pendente_conferencia` em `fontes_documentos` (`010_conferencia_fontes.sql`), com cobertura menor (`75` trechos na `v3`) que o Guia e as normas da ANVISA; já a TACO 4ª ed. não possui colunas de açúcares totais/adicionados e traz inconsistência editorial nos ácidos graxos do código `368` (*maminha grelhada*, mantido como `saturados_g = NULL` na migração `012`).
- **Aplicação frontend e telemetria isolada do OCR (`PENDENTE`):** o pipeline CI/CD do frontend (`#81`) aguarda o código React/Vite (`#48`, `#59`) e o secret `AZURE_STATIC_WEB_APPS_API_TOKEN`; no backend, o retorno antecipado de `image_base64` (pré-confirmação do usuário) ainda não grava registro próprio em `metricas_requisicao` (`#7`).
- **OCR muito abaixo da meta:** o Tesseract acertou 6,6% dos campos e encontrou 13% dos alergênicos nas 19 fotos (§6.6). O fluxo depende da confirmação do usuário. PaddleOCR e Gemini Vision não foram medidos, e faltam fotos das faixas P01–P03 e P07–P09.
- **Aplicação (Carlos, `PENDENTE`):** a resposta do OCR (`ExtractedOCRData`) só traz nome do produto e valores por 100 g; alergênicos e avisos de consistência não são devolvidos, e o usuário os informa na confirmação. Além disso, a leitura da foto antes da confirmação não grava registro próprio em `metricas_requisicao` (#7).
