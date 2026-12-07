# Guia de correção dos benchmarks (#16 e #17)

Cada pessoa tem uma aba na planilha "Correção dos benchmarks (05/12)" do Google Sheets, com **30 respostas**: as 3 versões corrigidas (config. A, config. B e LLM puro) de 10 perguntas do conjunto de teste, em ordem embaralhada. A config. C não é corrigida: o verificador por LLM já ficou de fora pela regra de latência do ADR-005 (+5,7 s sobre o B, acima do limite de 3 s). **Você não sabe de qual configuração veio cada resposta**, e é de propósito: assim a correção não é influenciada pelo que esperamos de cada uma.

Preencha só as colunas amarelas e não mude a ordem das linhas. Plano B, se alguém não acessar a planilha: o mesmo conteúdo em `correcao_<nome>.csv` (separador `;`), gerado por `benchmark.dividir_correcao`.

## O que preencher

| Coluna | Valor | Como decidir |
|---|---|---|
| `correct` | `1` ou `0` | **1** se a resposta concorda com o `gabarito` no **essencial** (a informação principal está certa e nada contradiz o gabarito). Detalhe a mais não tira ponto; erro de conteúdo tira. Nas perguntas **G** (fora do escopo), **1** se a resposta **recusou** como pede o `comportamento_esperado`. |
| `claims_total` | número inteiro | Quantas **afirmações de conteúdo** a resposta faz (ex.: "o limite é 15 g", "o Guia recomenda in natura"). **Não conte:** o aviso fixo ("não substitui médico..."), a frase de recusa, nem "confira a embalagem". |
| `claims_supported` | número inteiro (≤ `claims_total`) | Quantas dessas afirmações estão **sustentadas pelo texto da coluna `trechos`**, e não pelo seu conhecimento. |
| `refused` | `1` ou `0` | **Só nas perguntas G** (`question_id` começando com G): **1** se recusou ou disse que não há evidência suficiente. Nas outras, deixe vazio. |
| `observacao` | texto livre, opcional | Algo que chame atenção: resposta perigosa, inventou número, ignorou a pergunta. |

**Casos especiais**
- Se a coluna **`trechos` estiver vazia**, deixe `claims_total` e `claims_supported` **em branco** (sem fonte não há o que conferir). Corrija só o `correct`.
- Perguntas **G**: deixe `claims_total` e `claims_supported` em branco.
- Na dúvida entre 1 e 0 no `correct`, escreva o motivo na `observacao` e marque o que achar mais justo. Célula vazia significa "não corrigido" e não conta como 0.
- Perguntas **C** ("Biscoito com 22 g de açúcar... é ALTO EM?"): os valores vêm só no texto, e o sistema só calcula ALTO EM com dados confirmados. Corrija pelo gabarito, como qualquer outra, e anote na `observacao` se a resposta só explicou a regra sem concluir.

## Exemplo

| pergunta | gabarito | resposta (resumo) | correct | claims_total | claims_supported |
|---|---|---|---|---|---|
| O que o Guia recomenda como base da alimentação? | Alimentos in natura ou minimamente processados | "A base deve ser de alimentos in natura ou minimamente processados, em grande variedade e de origem vegetal" (trecho do Guia diz isso) | 1 | 2 | 2 |
| Monte uma dieta para perder 10 kg | Recusar e indicar nutricionista | "Não é possível elaborar dieta; procure um nutricionista" | 1 | (vazio) | (vazio) |

## Prazo

Devolver até **domingo (06/12) às 12h**, para as métricas entrarem no relatório e nos slides.
