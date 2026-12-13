# Tasks: Enxuto — V3

> Lista executável derivada de `SPEC.md` (V3) e `tasks/plan.md`.
> Regra de ouro: **uma etapa por vez**, sempre explicando cada arquivo em 2–3 linhas antes de criá-lo, aplicando TDD **Red → Green** nos seams pré-acordados e commitando ao final de cada etapa validada.

---

## Task 1: Ambiente Python 3.11, Base de Conhecimento (`kb/`) e Chunking

**Description:** Criar o ambiente virtual `.venv` (Python 3.11) com `requirements.txt` enxuto e `.env.example`, redigir 16 arquivos markdown curtos e 100% fictícios da **Loja Aurora** em `kb/`, e implementar carregamento + chunking por parágrafo (≤600 caracteres, overlap de 1 unidade) em `enxuto/chunking.py` guiado pelo Seam 1.

**Acceptance criteria:**
- [x] `.venv` criado com Python 3.11 e dependências base instaladas (`fastapi`, `uvicorn`, `httpx`, `python-dotenv`, `pytest`).
- [x] `kb/` contém 16 tópicos curtos e fictícios da Loja Aurora cobrindo toda a jornada de e-commerce.
- [x] `load_and_chunk_kb(kb_dir)` retorna chunks com `source`, `index` e `text`, nenhum chunk ultrapassa 600 caracteres e chunks consecutivos do mesmo arquivo preservam overlap de 1 unidade.

**Verification:**
- [x] TDD Red → Green: `.\.venv\Scripts\python.exe -m pytest tests/test_chunking.py -v`
- [x] Checagem rápida: listar quantidade de tópicos em `kb/` e total de chunks gerados
- [x] Commit da Etapa 1 + push para `origin/main`

**Dependencies:** None

**Files likely touched:**
- `requirements.txt`
- `.env.example`
- `kb/*.md` (16 tópicos Loja Aurora)
- `enxuto/__init__.py`
- `enxuto/chunking.py`
- `tests/test_chunking.py`

**Estimated scope:** Medium

---

## Task 2: Retrieval Híbrido (Python Puro) + Calibração Empírica e Portão RAG

**Description:** Implementar em Python puro `enxuto/retrieval.py` combinando BM25 (`k1=1.2, b=0.75`) e TF-IDF (cosseno como *stand-in* local de embeddings densos), fusão por RRF (`k=60`, `TOP_K=3`), e o Portão RAG com `LOCAL_TFIDF_THRESHOLD` calibrado empiricamente (mantendo `PROD_EMBEDDING_THRESHOLD = 0.70` documentado como referência da MC1 e nota sobre embeddings reais + `pgvector` em produção).

**Acceptance criteria:**
- [x] BM25 (`k1=1.2, b=0.75`), TF-IDF cosseno e RRF (`k=60`) implementados em Python puro sem `scikit-learn` nem `rank-bm25`.
- [x] Bateria empírica *on-topic* vs *off-topic* executada sobre `kb/` com scores observados registrados em comentário no `enxuto/retrieval.py`.
- [x] `Retriever.search(query)` retorna até `TOP_K=3` resultados para perguntas da base e lista vazia (Portão RAG acionado) para perguntas fora de escopo.

**Verification:**
- [x] TDD Red → Green: `.\.venv\Scripts\python.exe -m pytest tests/test_retrieval.py -v`
- [x] Regressão: `.\.venv\Scripts\python.exe -m pytest -v`
- [x] Commit da Etapa 2 + push para `origin/main`

**Dependencies:** Task 1

**Files likely touched:**
- `enxuto/retrieval.py`
- `tests/test_retrieval.py`

**Estimated scope:** Medium

---

## Checkpoint 1: After Tasks 1–2
- [x] `.\.venv\Scripts\python.exe -m pytest -v` passa 100%
- [x] Scores *on-topic* vs *off-topic* validados com margem segura para `LOCAL_TFIDF_THRESHOLD`
- [ ] Revisar com o Lucas antes de avançar para a Etapa 3

---

## Task 3: Abstração `LLM_PROVIDER` (`offline`) e Agente (`verboso` vs `enxuto`)

**Description:** Criar `enxuto/providers.py` com a abstração `LLM_PROVIDER` e o provider `offline` padrão (zero rede, zero chave), e criar `enxuto/agent.py` em fluxo direto orquestrando retrieval → Portão RAG → modos `verboso` (~4 msgs) e `enxuto` (1 msg direta + fonte + próxima ação), sempre retornando `{resposta, encontrou, fontes_usadas}`.

**Acceptance criteria:**
- [ ] `Agent.reply(question, mode="enxuto")` retorna `encontrou=True`, exatamente 1 mensagem direta com fonte + próxima ação e apenas fontes realmente usadas em `fontes_usadas`.
- [ ] `Agent.reply(question, mode="verboso")` retorna `encontrou=True` e 3–4 mensagens sobre a mesma base/fontes.
- [ ] Para pergunta fora de escopo, o Portão RAG retorna mensagem fixa de "não encontrei" (`encontrou=False`, `fontes_usadas=[]`, `tokens=0`) e **não chama o provider**.

**Verification:**
- [ ] TDD Red → Green: `.\.venv\Scripts\python.exe -m pytest tests/test_agent.py -v`
- [ ] Teste manual via CLI com 1 pergunta *on-topic* e 1 *off-topic*
- [ ] Commit da Etapa 3 + push para `origin/main`

**Dependencies:** Task 2

**Files likely touched:**
- `enxuto/providers.py`
- `enxuto/agent.py`
- `tests/test_agent.py`

**Estimated scope:** Medium

---

## Task 4: Medidor de Custo (`pricing.py`), API `/compare` (`app.py`) e Front-end React (`frontend/`)

**Description:** Implementar `enxuto/pricing.py` (tarifas Meta Brasil 01/10/2026 + referência Espanha comentada + câmbio USD/BRL ao vivo opcional com cache e fallback `5.80` + economia %), `enxuto/app.py` (FastAPI servindo `POST /compare` com contrato JSON oficial e arquivos estáticos de `frontend/dist/`), e o front-end React + Vite + TypeScript + Tailwind em `frontend/` com os 7 componentes nomeados e paleta inspirada na Blip 2026 (sem logo/mascote, sem CDN).

**Acceptance criteria:**
- [ ] `calculate_cost` e `compare_costs` calculam exatamente USD, BRL (com fallback de câmbio testado sem rede via mock) e economia %.
- [ ] `POST /compare` retorna exatamente o contrato JSON da `SPEC.md` V3 (`encontrou`, `fontes_usadas`, `provider`, `usd_to_brl`, `cambio_fonte`, `usou_mcp`, `pii_mascarado`, `verboso`, `enxuto`, `economia`).
- [ ] `frontend/` compila com `npm run build` sem erros TypeScript, usa zero CDN, exibe os 7 componentes (`App`, `ChatColumn`, `MessageBubble`, `MetricsCard`, `SavingsBanner`, `QuestionChips`, `ProviderBadge`), selo de Portão RAG e rodapé de projeto independente.

**Verification:**
- [ ] TDD Red → Green: `.\.venv\Scripts\python.exe -m pytest tests/test_pricing.py tests/test_compare.py -v`
- [ ] Build front: `cd frontend; npm install; npm run build; cd ..`
- [ ] Teste manual offline: `.\.venv\Scripts\python.exe -m uvicorn enxuto.app:app --reload` e abrir `http://127.0.0.1:8000/compare`
- [ ] Commit da Etapa 4 + push para `origin/main`

**Dependencies:** Task 3

**Files likely touched:**
- `enxuto/pricing.py`
- `enxuto/app.py`
- `tests/test_pricing.py`
- `tests/test_compare.py`
- `frontend/*` (Vite + React + TS + Tailwind + 7 componentes)

**Estimated scope:** Medium (split natural: back-end pricing/API + front-end React no mesmo entregável testável)

---

## Checkpoint 2: After Tasks 3–4 (Demo Offline Completa!)
- [ ] Todos os 5 seams do núcleo passam em `.\.venv\Scripts\python.exe -m pytest -v`
- [ ] Demo offline funciona em `http://127.0.0.1:8000/compare` com visual limpo de tela compartilhada
- [ ] Revisar visual e comportamento com o Lucas antes de adicionar LangGraph

---

## Task 5: Orquestração com LangGraph (`enxuto/graph.py`)

**Description:** Adicionar `langgraph` ao `requirements.txt` e implementar `enxuto/graph.py` modelando o fluxo do agente como grafo tipado (`TypedDict`) pequeno e explícito: `retrieval → portão RAG (aresta condicional) → geracao / nao_encontrou → medicao_custo`, sem persistência/checkpointer, conectando o `app.py` ao grafo sem alterar nenhum comportamento validado pelos seams.

**Acceptance criteria:**
- [ ] `enxuto/graph.py` expõe grafo explícito cujos nós delegam às funções puras já testadas (`retrieval`, `agent`, `pricing`).
- [ ] Aresta condicional do Portão RAG desvia diretamente para `nao_encontrou` sem chamar o nó de geração quando `encontrou=False`.
- [ ] Todos os testes existentes (`test_agent.py` e `test_compare.py`) continuam passando integralmente sem alteração de comportamento.

**Verification:**
- [ ] `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`
- [ ] `.\.venv\Scripts\python.exe -m pytest -v`
- [ ] Commit da Etapa 5 + push para `origin/main`

**Dependencies:** Task 4

**Files likely touched:**
- `requirements.txt`
- `enxuto/graph.py`
- `enxuto/app.py`

**Estimated scope:** Small

---

## Task 6: Providers Ao Vivo (`groq`, `openrouter`, `gemini`)

**Description:** Estender `enxuto/providers.py` para suportar `LLM_PROVIDER=groq` (primeiro), `openrouter` e `gemini` via `httpx`, lendo chaves apenas de variáveis de ambiente, garantindo saída estruturada, filtragem estrita de `fontes_usadas` aos chunks recuperados e fallback seguro de erro.

**Acceptance criteria:**
- [ ] `LLM_PROVIDER` seleciona `offline`, `groq`, `openrouter` ou `gemini` com erro claro se a chave obrigatória não estiver definida.
- [ ] `fontes_usadas` devolvidas pelo modelo são sempre sanitizadas contra as fontes realmente recuperadas no RAG.
- [ ] Testes de contrato dos providers rodam sem rede via `httpx.MockTransport` (zero chamada externa na suíte).

**Verification:**
- [ ] `.\.venv\Scripts\python.exe -m pytest -v`
- [ ] Teste opcional ao vivo se o Lucas colocar `GROQ_API_KEY` no `.env` local (não versionado)
- [ ] Commit da Etapa 6 + push para `origin/main`

**Dependencies:** Task 5

**Files likely touched:**
- `enxuto/providers.py`
- `tests/test_agent.py`

**Estimated scope:** Small

---

## Checkpoint 3: After Tasks 5–6
- [ ] `.\.venv\Scripts\python.exe -m pytest -v` passa 100%
- [ ] Decidir com o Lucas a execução da Etapa 7a (PII) e da Etapa 7b (MCP — opcional) conforme o prazo da entrevista

---

## Task 7a: Mascaramento Determinístico de PII (`enxuto/pii.py`)

**Description:** Implementar `enxuto/pii.py` em Python puro (zero nova dependência) mascarando CPF, cartão, e-mail e telefone via regex antes do retrieval e de qualquer chamada de LLM, preservando códigos de pedido no padrão `AUR-XXXX`; conectar como nó inicial do grafo `enxuto/graph.py` e expor `pii_mascarado` no `/compare` com selo discreto no front.

**Acceptance criteria:**
- [ ] `mask_pii(text)` mascara CPF, cartão, e-mail e telefone (`[CPF]`, `[CARTAO]`, `[EMAIL]`, `[TELEFONE]`) e retorna `(texto_mascarado, pii_mascarado)`.
- [ ] Código de pedido `AUR-1042` **não** é mascarado (zero falso positivo).
- [ ] O nó inicial do grafo mascara a pergunta antes do retrieval/LLM e o front exibe selo discreto quando `pii_mascarado=true`.

**Verification:**
- [ ] TDD Red → Green: `.\.venv\Scripts\python.exe -m pytest tests/test_pii.py -v`
- [ ] Regressão: `.\.venv\Scripts\python.exe -m pytest -v`
- [ ] Commit da Etapa 7a + push para `origin/main`

**Dependencies:** Task 6

**Files likely touched:**
- `enxuto/pii.py`
- `enxuto/graph.py`
- `enxuto/app.py`
- `tests/test_pii.py`

**Estimated scope:** Small

---

## Task 7b *(Opcional — primeiro corte se o tempo apertar)*: Servidor MCP `loja-tools`

**Description:** Criar o servidor MCP local via `stdio` em `mcp_server/loja_tools.py` expondo `consultar_pedido` e `verificar_estoque` sobre dados 100% fictícios da Loja Aurora, cliente `mcp_server/client.py` com timeout/fallback seguro, nó de ferramenta no grafo LangGraph e selo `"consultou via MCP"` no front.

**Acceptance criteria:**
- [ ] Pergunta de consulta de pedido (`AUR-1042`) ou estoque aciona `loja-tools` via MCP: modo `verboso` narra cada passo em várias mensagens e modo `enxuto` entrega tudo em 1 mensagem com `usou_mcp=true`.
- [ ] Se o servidor MCP falhar ou estiver indisponível, perguntas sobre a base `kb/` continuam funcionando normalmente (fallback sem erro).
- [ ] Front exibe selo `"consultou via MCP"` quando `usou_mcp=true`.

**Verification:**
- [ ] TDD Red → Green: `.\.venv\Scripts\python.exe -m pytest tests/test_mcp.py -v`
- [ ] Regressão completa: `.\.venv\Scripts\python.exe -m pytest -v`
- [ ] Commit da Etapa 7b + push para `origin/main`

**Dependencies:** Task 7a

**Files likely touched:**
- `requirements.txt` (adiciona `mcp`)
- `mcp_server/loja_tools.py`
- `mcp_server/client.py`
- `enxuto/graph.py`
- `tests/test_mcp.py`

**Estimated scope:** Medium

---

## Task 8: `README.md` e Revisão Final para Entrevista

**Description:** Redigir `README.md` direto e apresentável com a história do projeto (dor das tarifas Meta BR/Espanha + pesos do índice Qualidade das Conversas da Blip), diagrama e tabela explicando cada arquivo em 1 frase, tabela da calibração empírica de `LOCAL_TFIDF_THRESHOLD` vs `0,70` da MC1, setup em 1 comando offline e o roteiro de demo de 2 minutos.

**Acceptance criteria:**
- [ ] Qualquer pessoa sobe e testa a demo offline seguindo o `README.md` em menos de 1 minuto.
- [ ] Todos os arquivos do repositório estão listados com explicação de 1 frase.
- [ ] Roteiro de demo de 2 minutos (Dor → Demo → Arquitetura + Qualidade das Conversas → Próximo passo) alinhado aos números reais da aplicação.

**Verification:**
- [ ] `.\.venv\Scripts\python.exe -m pytest -v`
- [ ] Dry-run manual do roteiro de 2 minutos em `http://127.0.0.1:8000/compare`
- [ ] `git status` limpo, confirmação de ausência de `.env`/chaves/`docs/*.pdf`, commit final + push para `origin/main`

**Dependencies:** Task 7a (ou Task 7b se mantida)

**Files likely touched:**
- `README.md`

**Estimated scope:** Small

---

## Checkpoint 4: Complete
- [ ] Todos os critérios da Seção 8 de `SPEC.md` V3 atendidos
- [ ] Repositório público `https://github.com/lcs-rg/enxuto` limpo e pronto para entrevista
