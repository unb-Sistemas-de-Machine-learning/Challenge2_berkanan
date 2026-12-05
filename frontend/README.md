# Berkanan — Frontend Mobile First

Aplicação React + Vite para analisar dados nutricionais confirmados, comparar dois rótulos e enviar dúvidas à API. Não inclui login, histórico, chat, captura de imagem ou OCR no navegador.

## Rotas

- `/`: início, atalhos para os três fluxos e perfil opcional de saúde.
- `/rotulo`: formulário de conferência dos dados informados pelo usuário. A análise só é enviada após selecionar sólido/líquido e confirmar os campos.
- `/comparar`: formulários de dois produtos, com uma base comum de 100 g ou 100 ml.
- `/duvida`: pergunta em texto livre.

Rotas desconhecidas retornam ao início. Os resultados exibem a classificação recebida, a explicação da API, fontes, avisos e as mensagens de segurança fixas.

## Configuração e comandos

Configure `VITE_API_BASE_URL` sem barra final:

- Desenvolvimento: `http://127.0.0.1:8000` (fallback quando a variável não está definida).
- Produção: `https://berkanan-challenge-2.duckdns.org`.

```bash
npm ci
npm run dev
npm run lint
VITE_API_BASE_URL=http://127.0.0.1:8000 npm run build
npm run preview
```

O cliente chama somente `POST {VITE_API_BASE_URL}/api/analyze` e aplica timeout de 60 segundos.

## Privacidade e domínio

O perfil de diabetes/hipertensão fica somente em estado React enquanto a aplicação está aberta e, quando informado, é enviado exclusivamente em `user_profile`. A aplicação não persiste perfil, rótulos ou perguntas em localStorage, sessionStorage, IndexedDB, cookies ou analytics.

O frontend não calcula valores nutricionais nem afirma que um produto é livre de alergênicos. A foto do rótulo permanece fora do escopo desta entrega; os valores são informados e confirmados pelo usuário antes do envio.
