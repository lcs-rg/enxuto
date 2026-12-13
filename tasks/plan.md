# Implementation Plan: Enxuto — V3

Source spec: `SPEC.md` (V3 — briefing original preservado em `docs/ENXUTO-SPEC.md`)
Repositório remoto: `https://github.com/lcs-rg/enxuto` (público, branch `main`)

---

## Overview

Implementar o MVP **Enxuto** em camadas incrementais e explicáveis (8 etapas, com a Etapa 7 dividida em `7a` PII e `7b` MCP opcional): núcleo RAG híbrido em Python puro + FastAPI + front-end React/Vite/TS/Tailwind inspirado na paleta Blip 2026 (Etapas 1–4), orquestração explícita em **LangGraph** sem alterar comportamento (Etapa 5), providers ao vivo com fallback offline (Etapa 6), camadas opcionais de **mascaramento de PII** (`7a`) e **MCP `loja-tools`** (`7b`), e `README.md` com roteiro de demo de 2 minutos (Etapa 8).

---

## Architecture Decisions

1. **Núcleo RAG em Python puro (`BM25 k1=1.2, b=0.75` + `TF-IDF` + `RRF k=60`, `TOP_K=3`):**
   - *Racional:* zero `scikit-learn`/`rank-bm25`, instalação instantânea e matemática explicável linha a linha na entrevista.
2. **Calibração empírica de `LOCAL_TFIDF_THRESHOLD` + `PROD_EMBEDDING_THRESHOLD = 0.70` documentado:**
   - *Racional:* mantém a referência de produção da MC1 (`0.70` para embeddings densos) e calibra o limiar do TF-IDF esparso com scores *on-topic* vs *off-topic* registrados na Etapa 2.
3. **Front-end React + Vite + TypeScript + Tailwind em `frontend/` (build servido pelo FastAPI):**
   - *Racional:* 7 componentes nomeados (`App`, `ChatColumn`, `MessageBubble`, `MetricsCard`, `SavingsBanner`, `QuestionChips`, `ProviderBadge`), paleta Blip 2026 sem logo/mascote, fontes sem CDN (100% offline), zero regra de negócio no JS e 1 único comando `uvicorn` para subir a demo após build.
4. **Online opcional, nunca requisito:**
   - *Racional:* provider de LLM (`offline` padrão; `groq`/`openrouter`/`gemini` opcionais) e câmbio USD/BRL ao vivo com cache e fallback automático para `USD_TO_BRL=5.80` garantem que falha de rede nunca quebra a entrevista.
5. **Orquestração LangGraph como camada própria (Etapa 5):**
   - *Racional:* grafo tipado pequeno (`retrieval → portão RAG condicional → geração → medição de custo`), sem checkpointer/persistência; os testes já escritos nos seams provam que o comportamento não mudou.
6. **Etapa 7 dividida em `7a` (PII) e `7b` (MCP):**
   - *Racional:* mascaramento determinístico de PII via regex (`enxuto/pii.py`, ~30 linhas, zero dependência) é barato e conecta com Blip Studio / LGPD / EU AI Act; MCP `loja-tools` (`consultar_pedido` e `verificar_estoque` via `stdio`) fica isolado em `7b` como primeiro corte se o tempo apertar, com fallback seguro para a base se o servidor cair.
7. **TDD enxuto apenas nos seams públicos pré-acordados:**
   - *Racional:* ciclo Red → Green em `load_and_chunk_kb`, `Retriever.search`, `Agent.reply`, `calculate_cost`, `/compare`, `mask_pii` (`7a`) e `loja-tools`/fallback (`7b`).

---

## Dependency Graph

```text
Etapa 1: .venv (Python 3.11) + requirements.txt + kb/ (16 tópicos) + enxuto/chunking.py
    │
    ▼
Etapa 2: enxuto/retrieval.py (BM25 + TF-IDF + RRF em Python puro + calibração + Portão RAG)
    │
    ▼
Etapa 3: enxuto/providers.py (offline) + enxuto/agent.py (verboso/enxuto + saída estruturada)
    │
    ▼
Etapa 4: enxuto/pricing.py (tarifas + câmbio/fallback) + enxuto/app.py (/compare) + frontend/ (React)
    │
    ▼
Etapa 5: enxuto/graph.py (LangGraph sobre o núcleo testado, sem mudar comportamento)
    │
    ├──▶ Etapa 6: Providers ao vivo em enxuto/providers.py (Groq → OpenRouter → Gemini)
    │
    ├──▶ Etapa 7a: enxuto/pii.py (mascaramento determinístico de PII + nó inicial no grafo)
    │
    ├──▶ Etapa 7b (opcional): mcp_server/loja_tools.py + nó MCP + fallback + selo no front
    │
    └──▶ Etapa 8: README.md (história + dossiê Blip + arquitetura + roteiro de demo 2 min)
```

---

## Task List

### Phase 1: Base & Retrieval (Fundação RAG)
- [ ] **Task 1:** Setup `.venv` + `requirements.txt` + `.env.example` + `kb/` (16 tópicos Loja Aurora) + `enxuto/chunking.py` *(Seam 1)*
- [ ] **Task 2:** `enxuto/retrieval.py` em Python puro (BM25 + TF-IDF + RRF + calibração empírica + Portão RAG) *(Seam 2)*

### Checkpoint 1: Fundação RAG Validada
- [ ] `.\.venv\Scripts\python.exe -m pytest tests/test_chunking.py tests/test_retrieval.py -v` passa 100%
- [ ] Scores *on-topic* vs *off-topic* documentados no código justificando `LOCAL_TFIDF_THRESHOLD`
- [ ] Commits das Etapas 1 e 2 sincronizados em `origin/main`

### Phase 2: Agente, Custo & Tela React `/compare` (Demo Offline Completa)
- [ ] **Task 3:** `enxuto/providers.py` (`offline` padrão) + `enxuto/agent.py` (`verboso` vs `enxuto` + saída estruturada + Portão RAG) *(Seam 3)*
- [ ] **Task 4:** `enxuto/pricing.py` (tarifas Meta + câmbio ao vivo com cache/fallback) + `enxuto/app.py` (`POST /compare` + estáticos) + `frontend/` (React + Vite + TS + Tailwind, 7 componentes, paleta Blip 2026) *(Seams 4 e 5)*

### Checkpoint 2: Demo Offline Ponta a Ponta
- [ ] `.\.venv\Scripts\python.exe -m pytest -v` passa nos 5 seams do núcleo
- [ ] `frontend/dist/` compilado e servido por `uvicorn enxuto.app:app --reload` em `http://127.0.0.1:8000/compare` sem rede e sem chave
- [ ] Comparação exibe ~4 msgs (`US$ 0,0272`) vs 1 msg (`US$ 0,0068`, ~75% economia), fontes usadas e estado de Portão RAG (0 tokens)

### Phase 3: LangGraph & Providers Ao Vivo
- [ ] **Task 5:** `enxuto/graph.py` (LangGraph tipado com aresta condicional do Portão RAG) conectado ao `app.py`, provando zero regressão via os mesmos testes dos seams
- [ ] **Task 6:** Providers ao vivo (`groq` primeiro, depois `openrouter` e `gemini`) em `enxuto/providers.py` validados com `httpx.MockTransport`

### Checkpoint 3: Orquestração & Providers Validados
- [ ] `.\.venv\Scripts\python.exe -m pytest -v` passa 100% após LangGraph e providers ao vivo
- [ ] Demo continua 100% funcional offline e pronta para chave real no `.env` local

### Phase 4: Camadas Opcionais & Acabamento para Entrevista
- [ ] **Task 7a:** `enxuto/pii.py` (mascaramento determinístico de CPF, cartão, e-mail e telefone preservando códigos `AUR-XXXX`) + nó inicial no grafo + `pii_mascarado` no `/compare` *(Seam 6a)*
- [ ] **Task 7b *(opcional — primeiro corte se o tempo apertar)*:** `mcp_server/loja_tools.py` (`consultar_pedido`, `verificar_estoque` via `stdio`) + nó de ferramenta no grafo + selo `"consultou via MCP"` no front + fallback seguro *(Seam 6b)*
- [ ] **Task 8:** `README.md` (história, dados de Qualidade das Conversas / tarifas BR e Espanha, tabela de arquivos em 1 frase, setup e roteiro de demo de 2 minutos) + revisão final

### Checkpoint 4: Pronto para Entrevista
- [ ] Todos os critérios da Seção 8 da `SPEC.md` V3 validados
- [ ] `git status` limpo, nenhum `.env`, chave ou `docs/*.pdf` no histórico e `origin/main` atualizado

---

## Risks and Mitigations

| Risk | Impact | Mitigation |
| :--- | :---: | :--- |
| Tokenização em PT-BR derrubar score TF-IDF de perguntas válidas | High | Normalizar minúsculas, remover acentos (NFD)/pontuação e filtrar stopwords PT-BR em `retrieval.py`, calibrando empiricamente na Etapa 2. |
| API pública de câmbio fora do ar ou sem internet na hora da demo | High | Timeout curto (ex.: 2s), cache do último valor obtido e fallback imediato para `USD_TO_BRL=5.80` sem lançar exceção. |
| Regex de PII mascarar código de pedido do MCP (falso positivo) | Med | Padronizar códigos de pedido com prefixo `AUR-XXXX` e testar explicitamente a preservação em `tests/test_pii.py`. |
| Servidor MCP `stdio` travar ou cair durante a apresentação | Med | Timeout curto no cliente MCP + captura de exceção com fallback transparente para respostas da base `kb/` (Etapa 7b é opcional). |
| Prazo apertar antes das entrevistas (10–18/12/2026) | High | A demo offline completa já nasce na **Etapa 4** e o LangGraph na **Etapa 5**; **Etapa 7b (MCP)** é explicitamente o primeiro corte sem prejudicar o núcleo. |
| Vazamento de chave de API ou PDF privado no repo público | High | `.gitignore` já bloqueia `.env`, `.env.*`, `node_modules/` e `docs/*.pdf`; checagem de `git status` antes de cada commit. |
