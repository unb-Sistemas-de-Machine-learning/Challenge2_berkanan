# Correção às cegas dos benchmarks de 05/12

Correção manual das rodadas `verificador_20261205` (configurações A e B) e `rag_vs_llm_puro_20261205` (A-LLM_PURO). A configuração C não foi corrigida: foi rejeitada pela latência (+5,7 s sobre B, acima do limite de 3 s do ADR-005), então a fidelidade não mudaria a decisão.

## Como foi feita

1. `python -m benchmark.dividir_correcao dividir ... --excluir-configs C` embaralhou as respostas e dividiu as perguntas entre os cinco integrantes. Cada um recebeu as três versões (A, B e LLM puro) das mesmas 10 perguntas, sem saber de qual configuração vinha cada resposta.
2. A correção foi feita em uma planilha compartilhada, com uma aba por pessoa e as instruções do `GUIA_CORRECAO.md`.
3. As notas foram copiadas da planilha para `correcao_<nome>.csv`, e `python -m benchmark.dividir_correcao juntar` as devolveu às linhas originais (`correcao_corrigida.csv` em cada rodada). `chave.json` liga cada `id_correcao` à rodada e à linha de origem.
4. `metricas.json` é a saída de `python -m benchmark.metrics` sobre as duas `correcao_corrigida.csv` concatenadas.

## Cobertura

- **40 das 50 perguntas corrigidas** (4 das 5 abas). Uma aba não foi preenchida até o fechamento. Como a divisão é por pergunta, as 10 que faltam saem igualmente de A, B e LLM puro, e a comparação continua pareada. Células vazias ficam fora das médias e não contam como 0.
- **Alinhamento de uma aba:** em `correcao_Davi.csv`, as notas da planilha estavam deslocadas uma linha para baixo em relação às respostas (a observação de cada linha descrevia a resposta da linha anterior, nas 30 linhas). As notas foram alinhadas à resposta correta antes do `juntar`. As demais abas foram conferidas (observação × categoria da pergunta, `refused` só nas perguntas G) e não tinham deslocamento.

## Resultado

| Config. | Acerto | Fidelidade | Recusa correta | Mediana | Chamadas ao LLM |
|---|---|---|---|---|---|
| A | 55,0% (40) | 83,1% (27) | 100% (5) | 7,3 s | 0,88 |
| B | 55,0% (40) | 78,1% (27) | 100% (5) | 7,4 s | 0,88 |
| A-LLM_PURO | 75,0% (40) | 0% (não cita fonte) | 60% (5) | 7,6 s | 0,88 |
| C | não corrigido | não corrigido | — | 13,1 s | 1,88 |

Entre parênteses, o número de respostas avaliadas. Leitura e tabela por categoria: `docs/relatorio/relatorio_final.md`, §6.4 e §6.5.
