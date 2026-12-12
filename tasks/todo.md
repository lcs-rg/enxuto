# Tasks: Enxuto — V1

> Lista executável derivada de `SPEC.md` e `tasks/plan.md`.
> Regra de ouro: **uma etapa por vez**, sempre explicando cada arquivo em 2–3 linhas antes de criá-lo, aplicando TDD **Red → Green** nos 5 seams pré-acordados e commitando ao final de cada etapa validada.

---

## Task 1: Ambiente Python 3.11, Base de Conhecimento (`kb/`) e Chunking

**Description:** Criar o ambiente virtual `.venv` (Python 3.11) com `requirements.txt` enxuto e `.env.example`, redigir 16 arquivos markdown curtos e fictícios da **Loja Aurora** em `kb/` cobrindo toda a jornada de e-commerce, e implementar o carregamento + chunking por parágrafo (máximo de 600 caracteres, overlap de 1 unidade) em `enxuto/chunking.py` guiado pelo Seam 1.

**Acceptance criteria:**
- [ ] `.venv` criado com Python 3.11 e dependências de `requirements.txt` instaladas (`fastapi`, `uvicorn`, `httpx`, `python-dotenv`, `pytest`).
- [ ] `kb/` contém 16 tópicos curtos e 100% fictícios da Loja Aurora (troca/devolução, troca de tamanho, prazos, frete grátis, rastreio, Pix, cartão, cupom, carrinho abandonado, cancelamento, reembolso, defeito/garantia, guia de medidas, horário de atendimento, endereço incorreto, nota fiscal).
- [ ] `load_and_chunk_kb(kb_dir)` retorna chunks com `source`, `index` e `text`, nenhum chunk ultrapassa 600 caracteres e chunks sequenciais do mesmo documento preservam overlap de 1 unidade.

**Verification:**
- [ ] TDD Red → Green: `.\.venv\Scripts\python.exe -m pytest tests/test_chunking.py -v`
- [ ] Checagem rápida: rodar comando Python listando quantidade de arquivos em `kb/` e total de chunks gerados
- [ ] Commit da Etapa 1 + push para `origin/main`

**Dependencies:** None

**Files likely touched:**
- `requirements.txt`
- `.env.example`
- `kb/*.md` (16 tópicos curtos da Loja Aurora)
- `enxuto/__init__.py`
- `enxuto/chunking.py`
- `tests/test_chunking.py`

**Estimated scope:** Medium

---

## Task 2: Retrieval Híbrido (Python Puro) + Calibração Empírica e Portão RAG

**Description:** Implementar em Python puro `enxuto/retrieval.py` combinando BM25 (`k1=1.2, b=0.75`) e TF-IDF (cosseno como *stand-in* local de embeddings densos), fusão por RRF (`k=60`, `TOP_K=3`), e o Portão RAG usando `LOCAL_TFIDF_THRESHOLD` calibrado empiricamente sobre a base `kb/` (mantendo `PROD_EMBEDDING_THRESHOLD = 0.70` documentado como referência da MC1 e nota sobre troca por embeddings + `pgvector` em produção).

**Acceptance criteria:**
- [ ] BM25 (`k1=1.2, b=0.75`), TF-IDF cosseno e RRF (`k=60`) implementados em Python puro sem `scikit-learn` nem `rank-bm25`.
- [ ] Calibração empírica executada com bateria de perguntas *on-topic* e *off-topic*, com scores observados registrados em comentário no `enxuto/retrieval.py` justificando `LOCAL_TFIDF_THRESHOLD`.
- [ ] `Retriever.search(query)` retorna até `TOP_K=3` resultados ranqueados para perguntas da base e lista vazia (Portão RAG acionado) para perguntas fora de escopo.

**Verification:**
- [ ] TDD Red → Green: `.\.venv\Scripts\python.exe -m pytest tests/test_retrieval.py -v`
- [ ] Regressão: `.\.venv\Scripts\python.exe -m pytest -v`
- [ ] Commit da Etapa 2 + push para `origin/main`

**Dependencies:** Task 1

**Files likely touched:**
- `enxuto/retrieval.py`
- `tests/test_retrieval.py`

**Estimated scope:** Medium

---

## Checkpoint 1: After Tasks 1–2
- [ ] `.\.venv\Scripts\python.exe -m pytest -v` passa 100%
- [ ] Separação clara entre scores *on-topic* e *off-topic* validada empiricamente
- [ ] Revisar com o Lucas antes de avançar para a Fase 2 (Agente + `/compare`)

---

## Task 3: Abstração `LLM_PROVIDER` (`offline`) e Agente (`verboso` vs `enxuto`)

**Description:** Criar `enxuto/providers.py` com a interface de provider selecionada por `LLM_PROVIDER` e implementação `offline` padrão (zero rede, zero chave), e criar `enxuto/agent.py` orquestrando retrieval → Portão RAG → geração nos modos `verboso` (~4 mensagens com saudação/contexto/follow-up) e `enxuto` (1 mensagem direta + fonte + próxima ação), sempre retornando `{resposta, encontrou, fontes_usadas}`.

**Acceptance criteria:**
- [ ] `Agent.reply(question, mode="enxuto")` retorna `encontrou=True`, exatamente 1 mensagem em `resposta` contendo resposta direta, fonte e próxima ação, e `fontes_usadas` contendo apenas fontes efetivamente utilizadas.
- [ ] `Agent.reply(question, mode="verboso")` retorna `encontrou=True` e 3–4 mensagens em `resposta` sobre a mesma base/fontes.
- [ ] Para pergunta fora de escopo, o Portão RAG devolve resposta fixa de "não encontrei" (`encontrou=False`, `fontes_usadas=[]`, `tokens=0`) e **não chama o provider** (verificado com espião/stub no teste).

**Verification:**
- [ ] TDD Red → Green: `.\.venv\Scripts\python.exe -m pytest tests/test_agent.py -v`
- [ ] Teste manual via CLI com 1 pergunta *on-topic* (ex.: troca de tamanho) e 1 *off-topic* (ex.: previsão do tempo)
- [ ] Commit da Etapa 3 + push para `origin/main`

**Dependencies:** Task 2

**Files likely touched:**
- `enxuto/providers.py`
- `enxuto/agent.py`
- `tests/test_agent.py`

**Estimated scope:** Medium

---

## Task 4: Medidor de Custo (`pricing.py`) e Tela `/compare` (`app.py`)

**Description:** Implementar `enxuto/pricing.py` com as tarifas Meta Brasil de 01/10/2026 (`service/utility/auth = US$ 0,0068`, `marketing = US$ 0,0625`), câmbio configurável (`USD_TO_BRL`, padrão `5.80`) e economia percentual; implementar `enxuto/app.py` (FastAPI) expondo `GET /compare` (página HTML simples lado a lado) e `POST /compare` (API JSON) funcionando 100% offline.

**Acceptance criteria:**
- [ ] `calculate_cost` calcula exatamente USD, BRL (com câmbio configurável) e `compare_costs` calcula economia percentual (ex.: 4 msgs vs 1 msg = 75%).
- [ ] `POST /compare` recebe `{pergunta, usd_to_brl?}` e devolve os blocos `verboso`, `enxuto` e `economia_percentual` com mensagens, custos, tokens estimados, `encontrou` e `fontes_usadas`.
- [ ] `GET /compare` renderiza interface web limpa lado a lado (sem build frontend) com exemplos clicáveis de pergunta *on-topic* e *off-topic*.

**Verification:**
- [ ] TDD Red → Green: `.\.venv\Scripts\python.exe -m pytest tests/test_pricing.py tests/test_compare.py -v`
- [ ] Regressão completa (todos os 5 seams): `.\.venv\Scripts\python.exe -m pytest -v`
- [ ] Teste manual: subir `.\.venv\Scripts\python.exe -m uvicorn enxuto.app:app --reload` e validar `http://127.0.0.1:8000/compare` offline
- [ ] Commit da Etapa 4 + push para `origin/main`

**Dependencies:** Task 3

**Files likely touched:**
- `enxuto/pricing.py`
- `enxuto/app.py`
- `tests/test_pricing.py`
- `tests/test_compare.py`

**Estimated scope:** Medium

---

## Checkpoint 2: After Tasks 3–4 (Demo Offline Completa)
- [ ] Todos os 5 seams públicos passam em `.\.venv\Scripts\python.exe -m pytest -v`
- [ ] Demo offline funciona em `http://127.0.0.1:8000/compare` mostrando ~4 msgs (`US$ 0,0272`) vs 1 msg (`US$ 0,0068`, ~75% de economia)
- [ ] Pergunta fora de escopo cai no Portão RAG com 0 tokens de geração
- [ ] Revisar com o Lucas antes de avançar para os providers ao vivo

---

## Task 5: Providers Ao Vivo (`groq`, `openrouter`, `gemini`) atrás da mesma abstração

**Description:** Estender `enxuto/providers.py` para suportar `LLM_PROVIDER=groq` (primeiro), `openrouter` e `gemini` usando `httpx`, lendo chaves exclusivamente via variáveis de ambiente (`GROQ_API_KEY`, `OPENROUTER_API_KEY`, `GEMINI_API_KEY`) e mantendo o Portão RAG e a saída estruturada garantidos antes e depois da chamada ao modelo.

**Acceptance criteria:**
- [ ] Seleção por `LLM_PROVIDER` instancia corretamente `offline`, `groq`, `openrouter` ou `gemini` (e falha com mensagem clara se a chave obrigatória estiver ausente).
- [ ] Respostas dos providers respeitam `{resposta, encontrou, fontes_usadas}`, filtrando `fontes_usadas` para aceitar apenas fontes realmente recuperadas no RAG.
- [ ] Testes automatizados validam payloads/respostas HTTP dos providers sem rede via `httpx.MockTransport` (zero chamada externa na suíte).

**Verification:**
- [ ] `.\.venv\Scripts\python.exe -m pytest -v`
- [ ] Teste opcional ao vivo (se Lucas configurar `GROQ_API_KEY` localmente no `.env` não versionado)
- [ ] Commit da Etapa 5 + push para `origin/main`

**Dependencies:** Task 4

**Files likely touched:**
- `enxuto/providers.py`
- `tests/test_agent.py` (ou 1 bloco enxuto de contrato de provider mantendo suíte pequena)

**Estimated scope:** Small

---

## Task 6: `README.md` e Revisão Final para a Entrevista

**Description:** Escrever `README.md` claro e direto contendo a história do projeto (dor de custo por mensagem WhatsApp Brasil), explicação visual da arquitetura e de cada arquivo em 1 frase, tabela da calibração empírica do TF-IDF vs `0,70` da MC1, comando único para rodar offline e o roteiro de demo de 2 minutos.

**Acceptance criteria:**
- [ ] `README.md` permite subir e testar a demo offline em menos de 1 minuto seguindo os comandos documentados.
- [ ] Tabela de arquivos permite ao Lucas explicar cada módulo em 1 frase.
- [ ] Roteiro de demo de 2 minutos (Dor → Demo → Arquitetura → Próximo passo) incluído e alinhado aos números reais da aplicação.

**Verification:**
- [ ] `.\.venv\Scripts\python.exe -m pytest -v`
- [ ] Verificação manual do roteiro completo de 2 minutos em `/compare`
- [ ] `git status` limpo, conferência de ausência de `.env`/segredos, commit final + push para `origin/main`

**Dependencies:** Task 5

**Files likely touched:**
- `README.md`

**Estimated scope:** Small

---

## Checkpoint 3: Complete
- [ ] Todos os critérios da Seção 8 de `SPEC.md` marcados e validados
- [ ] Repositório `https://github.com/lcs-rg/enxuto` atualizado e limpo para apresentação na entrevista
