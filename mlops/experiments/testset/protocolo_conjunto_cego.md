# Conjunto cego de recall

Um terceiro conjunto de perguntas, escrito **sem olhar o código de busca**, para medir o recall do RAG num conjunto que nenhuma regra de busca pode ter visto.

| Arquivo | Conteúdo |
|---|---|
| [conjunto_cego.csv](conjunto_cego.csv) | As perguntas (mesmo formato do conjunto de teste) |
| [recall_gabarito_cego.csv](recall_gabarito_cego.csv) | Documento esperado e trecho-chave de cada pergunta |

## Por que existe

O projeto já tem dois conjuntos:
- o **conjunto de teste** (50 perguntas), congelado para a medição final;
- o **conjunto de validação** (25 perguntas), onde a busca pode ser ajustada.

Na revisão do #75, parte do vocabulário do roteamento por tema da `base_conhecimento_v3` aparecia **só** em perguntas do conjunto de teste, como "regra de ouro", "publicidade" e "passos". Com isso, o recall no conjunto de teste deixa de ser uma medida cega para essas regras. O conjunto cego resolve isso: ele é escrito depois das regras, por alguém que não as leu, e medido **uma única vez**.

## Quem escreve e o que não abrir

Escreve quem **não leu** as regras de busca. Enquanto escreve as perguntas, **não abra**:
- `backend/chroma_client.py` (nem o diff do #75);
- `conjunto_de_teste.csv` e `conjunto_validacao.csv`, para não repetir sem querer o jeito de perguntar.

Para preencher o **gabarito**, depois que as perguntas estiverem escritas, é preciso abrir as fontes oficiais. Isso é permitido.

## Quantas perguntas

Entre 12 e 16. Só categorias que dependem de documento indexado:

| Prefixo | Categoria | Quantidade | Documentos possíveis |
|---|---|---|---|
| `AX` | Guia Alimentar | 4 | Guia Alimentar para a População Brasileira |
| `BX` | Rotulagem ANVISA | 4 | RDC 429/2020, IN 75/2020 |
| `EX` | Alergênicos | 3 a 4 | RDC 727/2022, Lei 10.674/2003 |
| `FX` | Saúde (OMS e SBD) | 3 a 4 | OMS – Guideline: Sodium intake for adults and children; OMS – Guideline: Sugars intake for adults and children; Diretrizes da Sociedade Brasileira de Diabetes (SBD) |

Numere `AX01`, `AX02`, … O `X` separa estas perguntas das do teste (`A01`) e das da validação (`AV01`).

## Como escrever cada pergunta

1. **Pense como um consumidor no mercado**, não como quem conhece a norma. Por exemplo: "Posso confiar no 'zero açúcar' da embalagem?", e não "O que diz o art. X da RDC 429 sobre alegações?".
2. **Uma dúvida por pergunta**, com resposta que esteja em **um** dos documentos da tabela acima.
3. **Evite copiar as palavras do documento.** Use as palavras que uma pessoa comum usaria. Se a pergunta repetir a frase exata da norma, a busca acerta por coincidência de texto, e o teste fica fácil demais.
4. **Varie os temas**, cobrindo partes diferentes de cada documento.
5. Preencha as colunas do `conjunto_cego.csv`:
   - `Categoria`: o nome da tabela acima;
   - `Resposta esperada (gabarito)`: resposta curta, tirada da fonte;
   - `Fonte esperada`: o documento;
   - `Comportamento esperado`: `Responder com citação`;
   - `Métrica`: `Recall`;
   - `Conferir na fonte`: `Não`.

## Como preencher o gabarito

Para cada pergunta, abra o documento oficial e ache o trecho que responde. Uma linha por pergunta no `recall_gabarito_cego.csv`:

| Coluna | O que vai |
|---|---|
| `ID` | O mesmo ID da pergunta |
| `documento_esperado` | O nome **exato** do documento, como na coluna "Documentos possíveis" acima |
| `trechos_chave` | Um pedaço **literal** do texto da fonte, de 3 a 8 palavras, que só aparece no trecho certo. Para aceitar mais de um trecho, separe com ` \|\| ` |
| `pagina_referencia` | Página (Guia, OMS, SBD) ou deixe vazio para normas |
| `observacao` | Artigo ou anexo, no caso das normas (por exemplo, `Art. 18`) |

O trecho-chave é copiado **da fonte**, nunca da resposta do sistema.

## Conferir antes do commit

De dentro de `mlops/experiments`:

```bash
python -m benchmark.testset testset/conjunto_cego.csv
python -m benchmark.recall --validar --gabarito testset/recall_gabarito_cego.csv
```

O segundo comando confere se cada trecho-chave existe de verdade no texto indexado (`data/fontes_rag`). Os avisos de "0 perguntas, plano prevê…" do primeiro comando são esperados, porque o conjunto cego não segue as quantidades do plano.

## Congelar e medir uma vez

1. **Commit das perguntas e do gabarito antes de qualquer medição.** A data do commit é a prova de que o conjunto veio antes do resultado.
2. Medir **uma vez**, com a `v2` (linha de base) e com a `v3`:

   ```bash
   python -m benchmark.recall --k 3 --collection base_conhecimento_v2 \
     --testset testset/conjunto_cego.csv --gabarito testset/recall_gabarito_cego.csv
   python -m benchmark.recall --k 3 --collection base_conhecimento_v3 \
     --testset testset/conjunto_cego.csv --gabarito testset/recall_gabarito_cego.csv
   ```

3. **Nada é ajustado olhando para esse resultado.** Ele vai para o relatório como está, ao lado do recall no conjunto de teste e na validação, com a explicação desta página.
4. Registrar o resultado em `docs/processo/historico_ml.md`.

Se depois disso a busca mudar de novo, o conjunto cego já não é cego para a versão nova. Uma nova medição cega exigiria perguntas novas.
