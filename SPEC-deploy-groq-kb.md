# Spec Delta: Deploy Containerizado, Groq Ao Vivo e KB Ampliada (30 Tópicos)

Status: implemented

## Objective

Evoluir o MVP **Enxuto** (V3 entregue em `SPEC.md`) para apresentação pública e testes sem respostas estáticas:
1. Empacotar toda a aplicação (front React + FastAPI + LangGraph + KB + MCP `stdio`) em **1 container Docker multi-stage** com deploy automático via **GitHub Actions** para **Hugging Face Spaces (Docker)** mantendo o `README.md` do GitHub limpo (frontmatter YAML injetado somente no Space).
2. Expandir a base `kb/` de **16 → 30 tópicos fictícios da Loja Aurora** (8 de atendimento/serviços + 6 de catálogo/tecidos), ampliar o catálogo fictício do servidor MCP `loja-tools` e **recalibrar empiricamente** `LOCAL_TFIDF_THRESHOLD` com uma bateria maior de perguntas fraseadas como cliente real + teste de regressão dos chips atuais.
3. Endurecer o uso de **Groq ao vivo**: transparência real de `provider` (`"groq"` vs `"offline (fallback)"`), redação via Groq também para retornos do MCP com **validação determinística de códigos e números** (fallback automático para template se o LLM alterar/omitir dados factuais), e **rate limit por IP** em `POST /compare` pensando no deploy público.

## Current Behavior

- Base `kb/` possui 16 tópicos (32 chunks) com `LOCAL_TFIDF_THRESHOLD = 0.14` (ver `SPEC.md` Seção 2.1).
- `_OpenAICompatibleProvider` e `GeminiProvider` degradam silenciosamente para `OfflineProvider`, mas `/compare` continuava exibindo o nome do provider configurado (`"groq"`).
- `geracao_mcp_node` usa apenas templates determinísticos mesmo com `LLM_PROVIDER=groq`.
- Não há `Dockerfile`, workflow de deploy para HF Spaces nem rate limit por IP em `POST /compare`.

## New Behavior

- **KB de 30 tópicos** (`kb/*.md`: 16 originais + 8 serviços/atendimento + 6 catálogo/tecidos) + 6 pedidos e 14 SKUs fictícios em `mcp_server/loja_tools.py`.
- **Recalibração empírica** registrada em `enxuto/retrieval.py` sobre bateria ampliada de perguntas naturais de clientes + teste de regressão travando o Top-1 de todos os chips da tela.
- **Provider honesto & unificado:** chips e perguntas digitadas percorrem exatamente o mesmo fluxo decidido por `LLM_PROVIDER`; em erro de rede/API, `provider` reporta `"offline (fallback)"`.
- **Groq no MCP com guardião factual:** quando `LLM_PROVIDER != offline`, o LLM redige a resposta a partir do JSON do MCP; um validador determinístico verifica se código do pedido (`AUR-XXXX`), rastreio e quantidades aparecem exatamente na resposta — se falhar, cai no template determinístico.
- **Rate limit por IP em `POST /compare`:** janela deslizante em memória (padrão `20 req/min` configurável via `RATE_LIMIT_PER_MINUTE`, suportando `X-Forwarded-For`), devolvendo HTTP `429`.
- **Container & CI/CD:** `Dockerfile` multi-stage (Node 22 + Python 3.11 slim, usuário não-root, `${PORT:-7860}`), `.dockerignore` e `.github/workflows/deploy-hf-space.yml` injetando frontmatter YAML apenas no Space a cada push em `main`.

## Success Criteria

- [ ] `kb/` contém exatamente 30 arquivos `.md` fictícios da Loja Aurora (todos os chunks ≤ 600 chars) e todos os chips atuais passam no teste de regressão Top-1.
- [ ] Nova calibração empírica (*on-topic* natural vs *off-topic* limítrofe) registrada em `enxuto/retrieval.py` e `README.md`.
- [ ] Falha de rede/API em provider ao vivo retorna `"provider": "offline (fallback)"` (sem mascarar erro).
- [ ] Resposta MCP via Groq valida códigos/números exatos e faz fallback automático para o template se o modelo omitir ou alterar qualquer dado factual.
- [ ] `POST /compare` aplica rate limit por IP retornando `429` ao exceder o limite configurado.
- [ ] `docker build` gera a imagem completa e o container responde `/health`, `GET /compare` e `POST /compare` na porta `7860` (inclusive MCP `stdio` dentro do container).
- [ ] Workflow `.github/workflows/deploy-hf-space.yml` sincroniza `main` → HF Space injetando o frontmatter YAML sem sujar o `README.md` do GitHub.

## Boundaries

- Herda todas as regras de `SPEC.md` V3 (sem banco de dados, sem chaves/segredos commitados, dados 100% fictícios da Loja Aurora, `README.md` do GitHub sem frontmatter do HF).
