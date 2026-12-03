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

> `A ESCREVER` — **João (R1/R2).** Visão geral do fluxo (foto → OCR → confirmação → coordenador por regras → agentes → verificador → resposta), com um diagrama. Para cada ADR, uma linha com a decisão, a alternativa descartada e o que mudou durante o projeto:
>
> | ADR | Tema |
> |---|---|
> | ADR-001 | Armazenamento híbrido e fontes de conhecimento |
> | ADR-002 | Extração de rótulos nutricionais |
> | ADR-003 | Backend centralizado |
> | ADR-004 | Orquestração dos agentes e contrato da API |
> | ADR-005 | Estratégia de verificação das respostas |
> | ADR-006 | Versionamento e ciclo de vida MLOps |
> | ADR-007 | Integração e entrega contínuas |
> | ADR-008 | Monitoramento e observabilidade |
> | ADR-009 | Implantação na Azure para validação Mobile First |
>
> Incluir a virada de 11/11 (o LLM deixa de ser o centro: OCR e regras primeiro, LLM só para explicar com fonte) e a decisão do Anexo XVI (#21, opção A).

---

## 3. Dados e fontes

> `A ESCREVER` — **Davi (R4).** Fontes oficiais usadas e por quê; carga da TACO (597 alimentos, regra de valor ausente ≠ 0) e dos limites da IN 75; evolução da base de conhecimento (v1 → v2 → v3: extração do HTML oficial, modelo de embeddings, tamanho do trecho); checagens de consistência (#23, #55) e o caso da linha 368 da TACO, em que o erro está na própria tabela oficial; regras de extração do OCR.

---

## 4. Aplicação

> `A ESCREVER` — **Carlos (R5).** API (`POST /api/analyze`, contrato com `confirmed_data` e `comparison_data`, #72); agente nutricional (RAG + classificação determinística); verificador por LLM (configuração C); integração do OCR; app web Mobile First (telas, confirmação dos dados lidos, compressão da foto no celular). Prints das telas.

---

## 5. Infraestrutura e MLOps

> `A ESCREVER` — **Caio (R6/R7).** Docker e Compose; CI/CD (testes, guardiões de governança #69 e de segurança/LGPD #74, frontend #81); deploy na Azure (região, custo, HTTPS, desligamento automático); versionamento de prompts (`mlops/prompts/`), índices e manifesto; monitoramento pela tabela `metricas_requisicao` e exportação das evidências (#68, #60).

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
- `PENDENTE`: OCR (#18), LLM puro × RAG (#17), conforme o que for entregue até 04/12.
