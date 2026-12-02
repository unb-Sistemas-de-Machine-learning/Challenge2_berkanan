# Frontend — Aplicação Web Mobile First (Pendente)

> **Status atual (14/11/2026):** `PENDENTE` — Aguardando entrega da implementação por **R5 (Carlos — Engenheiro de Software)**.

## 1. Escopo e Tecnologias Aprovadas

- **Stack aprovada:** React + Vite + Tailwind CSS.
- **Formato de entrega:** Aplicação web responsiva (**Mobile First**) executada diretamente no navegador do celular.
- **Proibições de escopo:** Não implementar aplicativo nativo Android/iOS, PWA ou OCR local no dispositivo sem aprovação prévia.

## 2. Fluxo Esperado no Dispositivo Móvel (ADR-002 e ADR-003)

1. Capturar a fotografia da tabela nutricional e da seção `"ALÉRGICOS"` do rótulo.
2. Permitir recorte básico e realizar **compressão da imagem no navegador antes do envio**:
   - Dimensão máxima de referência: **~1280 pixels** no maior lado;
   - Formato: **JPEG**;
   - Tamanho máximo aproximado: **até 300 KB** (preservando a legibilidade dos números e unidades).
3. Enviar a imagem comprimida / consulta para a API FastAPI (`POST /api/analyze` e futuras rotas de extração).
4. **Exibir os campos extraídos pelo OCR para revisão e confirmação obrigatória do usuário** antes da análise nutricional ou comparação.
5. Apresentar a análise fundamentada com citações das fontes oficiais, alertas para diabetes/hipertensão (quando aplicável), aviso obrigatório sobre alergênicos (conferir a embalagem) e aviso fixo de que o sistema não substitui orientação médica ou nutricional.

## 3. Integração com Infraestrutura e CI/CD (R6)

O pipeline de CI/CD para o frontend já está configurado e **ativa automaticamente** assim que `frontend/package.json` for adicionado por R5:

- **CI (`.github/workflows/ci.yml` — job `frontend-and-fullstack`):** executa `scripts/check_frontend.sh` (`npm ci`/`install`, `lint`, `typecheck`, `test` e `npm run build` se definidos no `package.json`) e roda `scripts/smoke_fullstack.sh` integrando `frontend/dist` com o container do backend FastAPI.
- **CD (`.github/workflows/deploy-frontend.yml`):** compila com `VITE_API_BASE_URL=https://berkanan-challenge-2.duckdns.org`, copia `infra/azure/staticwebapp.config.json` para `frontend/dist/` e publica no **Azure Static Web Apps (`Free`)** usando o secret `AZURE_STATIC_WEB_APPS_API_TOKEN` no Environment `azure-staging`.
- **Variável esperada no build Vite:** `VITE_API_BASE_URL` (staging atual: `https://berkanan-challenge-2.duckdns.org`).
