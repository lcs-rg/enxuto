# Implementation Plan: Enxuto — V1

Source spec: `SPEC.md` (briefing original em `docs/ENXUTO-SPEC.md`)
Repositório remoto: `https://github.com/lcs-rg/enxuto` (público, branch `main`)

---

## Overview

Implementar o MVP **Enxuto** em Python 3.11 + FastAPI em **6 etapas incrementais e testáveis** (uma etapa por vez com commit ao final), comparando um agente de atendimento WhatsApp em modo `verboso` (~4 mensagens) contra `enxuto` (1 mensagem) sobre a base fictícia da **Loja Aurora**, com RAG híbrido em Python puro (BM25 + TF-IDF + RRF), Portão RAG, saída estruturada, medidor de custo Meta Brasil (01/10/2026) e tela `/compare` 100% funcional offline.

---

## Architecture Decisions

1. **BM25 (`k1=1.2, b=0.75`) + TF-IDF + RRF (`k=60`, `TOP_K=3`) em Python puro:**
   - *Racional:* zero dependência pesada (`scikit-learn` / `rank-bm25`), instalação instantânea no `.venv` e matemática 100% transparente para explicar linha a linha na entrevista da Blip.
2. **Calibração empírica do Portão RAG (`LOCAL_TFIDF_THRESHOLD`) + referência de produção (`PROD_EMBEDDING_THRESHOLD = 0.70`):**
   - *Racional:* cosseno de TF-IDF esparso opera em escala menor que embeddings densos (MC1: `~0,77–0,81` *on-topic* vs `~0,57–0,63` *off-topic*). Manter `0.70` documentado como constante de produção e calibrar empiricamente `LOCAL_TFIDF_THRESHOLD` na Etapa 2 com scores registrados garante honestidade técnica e zero falso bloqueio na demo.
3. **Contrato estruturado único `{resposta, encontrou, fontes_usadas}`:**
   - *Racional:* `resposta: list[str]` representa cada mensagem individual enviada no WhatsApp (~4 no `verboso`, 1 no `enxuto`), permitindo contagem exata de custo Meta e exibição estrita apenas das fontes utilizadas.
4. **Abstração de Provider (`LLM_PROVIDER`) com `offline` como padrão:**
   - *Racional:* a demo roda sem rede e sem chave de API; os providers ao vivo (`groq`, `openrouter`, `gemini`) compartilham a mesma interface e respeitam o mesmo Portão RAG antes de qualquer chamada HTTP.
5. **TDD enxuto estritamente nos 5 seams públicos pré-acordados:**
   - *Racional:* entrega segurança de regressão (ciclo Red → Green) sem violar o limite de escopo (*"sem suíte extensa de testes"*). Seams: `load_and_chunk_kb`, `Retriever.search`, `Agent.reply`, `calculate_cost` e `/compare`.
6. **Ambiente virtual padrão (`python -m venv .venv`) com Python 3.11 + `requirements.txt` enxuto:**
   - *Racional:* elimina o conflito local detectado (`python` 3.11 vs `pip` global 3.13) e garante execução reproduzível com 1 comando.

---

## Dependency Graph

```text
Etapa 1: Ambiente (.venv, requirements.txt) + Base kb/ (15–18 tópicos) + enxuto/chunking.py
    │
    ▼
Etapa 2: enxuto/retrieval.py (BM25 + TF-IDF + RRF + Portão RAG + calibração empírica)
    │
    ▼
Etapa 3: enxuto/providers.py (abstração + offline) + enxuto/agent.py (verboso/enxuto)
    │
    ▼
Etapa 4: enxuto/pricing.py (tarifas Meta) + enxuto/app.py (tela /compare lado a lado)
    │
    ├──▶ Etapa 5: Providers ao vivo em enxuto/providers.py (Groq → OpenRouter → Gemini)
    │
    └──▶ Etapa 6: README.md (história + arquitetura + setup 1 comando + roteiro demo 2 min)
```

---

## Task List

### Phase 1: Base & Retrieval (Fundação RAG)
- [ ] **Task 1:** Setup `.venv` + `requirements.txt` + Base de conhecimento (`kb/`, 16 tópicos Loja Aurora) + `enxuto/chunking.py` *(Seam 1)*
- [ ] **Task 2:** Retrieval híbrido em Python puro (BM25 + TF-IDF + RRF) + calibração empírica e Portão RAG em `enxuto/retrieval.py` *(Seam 2)*

### Checkpoint 1: Fundação RAG Validada
- [ ] `pytest tests/test_chunking.py tests/test_retrieval.py -v` passa 100%
- [ ] Scores *on-topic* vs *off-topic* documentados e limiar `LOCAL_TFIDF_THRESHOLD` validado com folga clara
- [ ] Commits das Etapas 1 e 2 registrados e sincronizados em `origin/main`

### Phase 2: Agente, Custo & Tela `/compare` (Demo Offline Completa)
- [ ] **Task 3:** Abstração `LLM_PROVIDER` (`offline` padrão) em `enxuto/providers.py` + modos `verboso`/`enxuto` e saída estruturada em `enxuto/agent.py` *(Seam 3)*
- [ ] **Task 4:** Medidor de custo Meta (`enxuto/pricing.py`) + API e tela HTML `/compare` (`enxuto/app.py`) *(Seams 4 e 5)*

### Checkpoint 2: Demo Offline Ponta a Ponta
- [ ] `pytest -v` passa nos 5 seams públicos
- [ ] `uvicorn enxuto.app:app --reload` abre `/compare` sem internet e sem chave
- [ ] Pergunta da base exibe ~4 msgs (`US$ 0,0272`) no `verboso` vs 1 msg (`US$ 0,0068`, ~75% economia) no `enxuto`
- [ ] Pergunta fora de escopo cai no Portão RAG (`encontrou=False`, 0 tokens)

### Phase 3: Providers Ao Vivo & Acabamento para Entrevista
- [ ] **Task 5:** Implementar providers ao vivo (`groq` primeiro, depois `openrouter` e `gemini`) em `enxuto/providers.py` com validação sem rede via `httpx.MockTransport`
- [ ] **Task 6:** Redigir `README.md` (história do projeto, arquitetura explicável, setup em 1 comando e roteiro de demo de 2 minutos) + revisão final

### Checkpoint 3: Pronto para Entrevista
- [ ] Todos os critérios da Seção 8 da `SPEC.md` atendidos
- [ ] `git status` limpo, nenhum `.env` ou segredo no histórico e `origin/main` atualizado
- [ ] Cada arquivo do projeto explicável em 1 frase pelo Lucas

---

## Risks and Mitigations

| Risk | Impact | Mitigation |
| :--- | :---: | :--- |
| Tokenização simples em português (acentos/pontuação/stopwords) reduzir o score TF-IDF de perguntas válidas | High | Normalizar minúsculas, remover pontuação e acentos (NFD) e filtrar stopwords básicas de PT-BR no tokenizador de `retrieval.py`, validando empiricamente na Etapa 2. |
| Pergunta *off-topic* compartilhar 1 palavra genérica (ex.: "prazo" ou "loja") e furar o Portão RAG | High | Testar explicitamente perguntas limítrofes (*off-topic* puras e com vocabulário parecido) na calibração da Etapa 2 para escolher um `LOCAL_TFIDF_THRESHOLD` com margem segura. |
| Provider ao vivo (`groq`/`openrouter`/`gemini`) quebrar o formato JSON estruturado ou inventar fontes | Med | Validar e normalizar a saída no `agent.py`, filtrando `fontes_usadas` para aceitar apenas fontes presentes nos chunks recuperados, e manter fallback claro de erro. |
| Vazamento acidental de chave de API em commit | High | `.gitignore` já bloqueia `.env`/`.env.*`; `.env.example` só contém placeholders; checar `git status` e `git diff --staged` antes de cada commit. |

---

## Open Questions

Nenhuma pendência em aberto. Após sua aprovação deste plano e de `tasks/todo.md`, iniciamos imediatamente a **Etapa 1**.
