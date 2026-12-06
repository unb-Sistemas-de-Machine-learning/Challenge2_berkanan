# Benchmark de extração (OCR): Tesseract, 05/12/2026

Métricas 6 (acerto da extração) e 7 (custo e tempo), issues #18 e #24.

## Como foi rodado

| Item | Valor |
|---|---|
| Motor | Tesseract 5.3.0, idioma `por+eng`, pré-processamento do backend (tons de cinza + autocontraste) |
| Código | `benchmark/ocr_leituras.py` (PR #102, commit `85f91bb`) chamando `backend/ocr_extraction.extract_from_image_base64` |
| Ambiente | Imagem oficial do backend construída na `main` em `c5629da`, em CPU (AMD Ryzen 5 5500U) |
| Fotos | 19 fotos de 9 produtos (pasta `originais` do Drive da equipe; as fotos não vão para o Git) |
| Gabarito | `gabarito_usado/`, cópia dos PRs #89 (`347a8e7`), #96 (`103f067`) e #98 (`b0196e6`), validada com `benchmark.extraction --validar` (19 fotos, sem erros) |
| Comparação | `python -m benchmark.extraction gabarito_usado/ <rodada>/leituras.csv` → `resultado.json` |

Duas rodadas, nada ajustado entre elas:
- **`com_compressao/` (oficial):** cada foto é comprimida como o app (maior lado 1280 px, JPEG até 300 KB), porque é isso que chega ao servidor.
- **`sem_compressao/`:** a foto original, só para medir o efeito da compressão.

## Resultado

| Medida | Com compressão (oficial) | Original |
|---|---|---|
| Acerto dos campos (meta ≥ 85%) | **6,6%** (13 de 197) | 10,2% (20 de 197) |
| Alergênicos encontrados (recall) | **13,0%** | 13,0% |
| Tempo mediano por foto | **0,58 s** | 0,91 s |

Por condição (com compressão): boa 11,8%, curva 9,1%, reflexo 9,1%, e 0% em borrada, cortada, torta e pouca luz.

## Onde está o erro

Para cada valor do gabarito, verificamos se o número aparece **em qualquer lugar** do texto bruto do OCR (`ocr_texto.jsonl`):

| | Com compressão | Original |
|---|---|---|
| Extraído certo | 6,6% | 10,2% |
| Errado, mas o número aparece no texto (teto do erro do interpretador) | 7,6% | 8,6% |
| **O número não aparece no texto do OCR** | **85,8%** | **81,2%** |

A maior parte do erro é **o OCR não ler a tabela**: foto pegando a embalagem inteira, texto em colunas, embalagem curva, pouca luz. Exemplos no texto bruto: no `P04_boa`, "4,8" vira "48" (vírgula perdida) e "(g)" vira "(9)", que o interpretador toma como valor. No `P14_boa`, a tabela sai fragmentada e quase nenhum número aparece. Mesmo com um interpretador perfeito, o acerto ficaria abaixo de 20%. A segunda linha é um teto, porque o número pode aparecer no texto por coincidência.

## Conclusão

- **A meta de 85% não é atingida.** O OCR com Tesseract serve, no máximo, para pré-preencher alguns campos.
- **A confirmação obrigatória pelo usuário** (regra de segurança do projeto) é o que torna o fluxo seguro: o usuário revisa e corrige tudo antes da análise.
- **#24:** o PaddleOCR não foi implementado, e a reserva multimodal (Gemini Vision, ADR-002) não foi medida. Fica registrado como trabalho futuro.
- Amostra pequena (19 fotos, 9 produtos): os números são estimativas, mas a distância até a meta é grande demais para ser variação.
