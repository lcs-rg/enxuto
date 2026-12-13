# Spec: Enxuto — V3

> Fonte de verdade formal do projeto **Enxuto** (MVP de entrevista para o Programa de Estágio Tech.AI da Blip).
> Briefings preservados em `docs/` (`ENXUTO-SPEC.md` v1, `ENXUTO-SPECv2.md` v2, [`ENXUTO-SPEC v3.md`](docs/ENXUTO-SPEC%20v3.md) v3 — incorpora dossiê de pitch e camada opcional de mascaramento de PII).
> **Regra soberana:** clareza vale mais que sofisticação. Se o Lucas não conseguir explicar uma decisão de código na entrevista, ela não entra.

---

## 1. Objective

Construir um MVP local, explicável e apresentável de um agente de atendimento estilo WhatsApp para uma loja fictícia de e-commerce (**Loja Aurora** — moda e acessórios; zero marcas ou dados reais), demonstrando em 60 segundos a tese central:

> **Tratar a *mensagem* como unidade de custo, não só o token, e projetar o agente para resolver com o menor número de mensagens sem perder a resposta.**

### Dor de Negócio & Munição de Entrevista (WhatsApp Business Platform)

- Desde **01/07/2025**, a Meta cobra **por mensagem entregue** no WhatsApp, não mais por conversa de 24h.
- Desde **01/10/2026**, respostas de atendimento (**service messages**) também passam a ser cobradas à tarifa de utility após as **1.000 gratuitas por número/mês**.
- **Tarifas Meta no Brasil** (lista de 01/10/2026, USD por mensagem entregue — fontes: 360dialog.com e bigin.com, verificadas em 11/12/2026):
  - `marketing`: **US$ 0,0625**
  - `utility` / `authentication` / `service`: **US$ 0,0068**
  - *(Referência internacional documentada em `pricing.py`: Espanha `service` = **US$ 0,0200**, quase 3× o Brasil — mercado de expansão europeia da Blip.)*
- **Contexto estratégico validado no dossiê (12/12/2026):**
  - A própria Blip estimou impacto de **até 200%** nos custos de algumas empresas com a mudança tarifária; a Meta lançou o *Meta Business Agent* (cobrado por token), aumentando a pressão por eficiência.
  - No índice **Qualidade das Conversas** da Blip, **Relevância (peso 4)** e **Resolução (peso 3)** somam **70%** da nota, enquanto **Fluência** pesa apenas **10%** — a própria métrica premia resolver, não ser verboso.
  - Na prática, o Enxuto materializa o valor **Blip.Efficient/Simple** (*"ir direto ao ponto, eliminar excessos"*) no comportamento do agente.
- **Premissa da demo:** o número já ultrapassou a cota de 1.000 mensagens de serviço gratuitas no mês, portanto toda resposta enviada é cobrada. Premissa exibida explicitamente no cabeçalho da tela.

### Comparação Central (Mesma Pergunta, Mesma Base)

| Modo | Comportamento Esperado | Custo Meta Típico (service) |
| :--- | :--- | :---: |
| **`verboso`** | Responde com saudação, contexto expandido, confirmações e perguntas de *follow-up*, quebrando a resposta em ~4 mensagens (ou narrando passo a passo uma consulta MCP: *"vou consultar..."*, *"achei!"*, *"segue o rastreio"*). | ~4 msgs × US$ 0,0068 = **US$ 0,0272** |
| **`enxuto`** | Responde em **1 única mensagem**: resposta direta + fonte + próxima ação; só pergunta de volta se a informação for indispensável. Quando usa MCP, consulta e entrega tudo em 1 mensagem. | 1 msg × US$ 0,0068 = **US$ 0,0068** (~75% de economia) |

---

## 2. Tech Stack & Arquitetura em Camadas

### 2.1 Back-end & Núcleo RAG (Etapas 1 a 4 e 6)

- **Linguagem & Runtime:** Python **3.11** (ambiente isolado em `.venv/` via `python -m venv .venv`).
- **Dependências enxutas (`requirements.txt`):**
  - Núcleo (Etapas 1–4, 6 e 7a PII): `fastapi`, `uvicorn`, `httpx`, `python-dotenv`, `pytest`.
  - Camada de orquestração (Etapa 5): `langgraph` (somente o grafo, sem `langchain` pesado, sem checkpointer/persistência).
  - Camada opcional MCP (Etapa 7b): `mcp` (SDK oficial Python para servidor/cliente local via `stdio`).
- **Base de conhecimento (`kb/`):** 16 arquivos `.md` curtos da **Loja Aurora** (100% fictício): troca e devolução, troca de tamanho, prazos de entrega, frete grátis, rastreio, pagamento e Pix, parcelamento no cartão, cupom de desconto, recuperação de carrinho, cancelamento, reembolso/estorno, garantia/defeito, guia de medidas, horário de atendimento, endereço incorreto e nota fiscal.
- **Chunking (`enxuto/chunking.py`):** por parágrafo, máximo de **600 caracteres**, **overlap de 1 unidade**.
- **Retrieval Híbrido em Python Puro (`enxuto/retrieval.py`):**
  - **Sem `rank-bm25` e sem `scikit-learn`** — matemática implementada em Python puro para explicar linha a linha na entrevista.
  - **BM25** (`k1 = 1.2`, `b = 0.75`) + **TF-IDF** (cosseno como *stand-in* local dos embeddings densos), fusão por **RRF** (`k = 60`), `TOP_K = 3`.
  - **Nota de produção no código:** anotar explicitamente que em produção o TF-IDF local é substituído por embeddings densos reais + `pgvector` (como na MC1).
- **Portão RAG & Calibração de Limiar (`enxuto/retrieval.py`):**
  - Manter `PROD_EMBEDDING_THRESHOLD = 0.70` documentado no código (referência da calibração MC1 com embeddings densos: *on-topic* `~0,77–0,81` vs *off-topic* `~0,57–0,63`).
  - Calibrar `LOCAL_TFIDF_THRESHOLD` **empiricamente na Etapa 2** com perguntas *on-topic* e *off-topic* sobre `kb/`, registrando os scores observados no código.
  - O Portão RAG usa `LOCAL_TFIDF_THRESHOLD`: sem trecho acima do piso, **não chama nenhum modelo**, devolve mensagem fixa de "não encontrei" (`encontrou = False`, `fontes_usadas = []`, 0 tokens de geração). Vale para todos os providers.
- **Saída Estruturada (`enxuto/agent.py`):** `{resposta, encontrou, fontes_usadas}`, exibindo apenas as fontes que o agente marcou como usadas.
- **Abstração de Provider LLM (`enxuto/providers.py`) via `LLM_PROVIDER`:**
  - `offline` *(padrão)*: monta a resposta diretamente a partir dos trechos recuperados, sem rede e sem chave.
  - `groq` (primeiro ao vivo), `openrouter`, `gemini`: geração ao vivo reescrevendo a resposta a partir dos trechos; Portão RAG continua valendo em todos os modos.
  - Chaves lidas exclusivamente via variáveis de ambiente (`GROQ_API_KEY`, `OPENROUTER_API_KEY`, `GEMINI_API_KEY`).
- **Medidor de Custo & Câmbio (`enxuto/pricing.py`):**
  - Tabela de tarifas Meta Brasil (01/10/2026) isolada e fácil de atualizar (com `ES_SERVICE_MSG_USD = 0.0200` documentado como referência de expansão europeia).
  - **Online opcional, nunca requisito:** tenta buscar câmbio USD/BRL ao vivo em API pública (timeout curto) com **cache do último valor**; sem internet ou em falha de rede, degrada automaticamente para `USD_TO_BRL` configurado (padrão `5.80`) sem quebrar a demo.

### 2.2 Front-end da Tela de Comparação (`frontend/`, Etapa 4)

Peça enxuta de demonstração para a entrevista (critério: em **60 segundos**, quem assiste entende a diferença de custo sem precisar de explicação):

- **Stack:** React + Vite + TypeScript + Tailwind CSS em `frontend/` (Node.js 22).
  - Em desenvolvimento: Vite roda com proxy para a API FastAPI.
  - Em demo/local: `npm run build` gera `frontend/dist/` que o FastAPI serve estaticamente (1 único comando para subir a demo).
- **Componentes pequenos e nomeados pelo papel (7 componentes):**
  - `App`, `ChatColumn`, `MessageBubble`, `MetricsCard`, `SavingsBanner`, `QuestionChips`, `ProviderBadge`.
  - TypeScript tipando estritamente o contrato JSON do `POST /compare`. **Nenhuma regra de negócio no JavaScript** — o front apenas renderiza o JSON da API.
- **Identidade visual inspirada na Blip (Manual de Marca 2026 — sem logo nem mascote):**
  - Azuis principais: Blip Night `#072F73`, Blip Dark `#0C4EC0`, Blip Action `#1968F0`, Blip Blue Brand `#0096FA`, Blip Light `#C5D9FB` sobre neutros `#141414` a `#F5F5F5`.
  - Verde secundário (Mountain `#1BA766`, Shamrock `#35DE90`) **somente pontual**, para destacar economia; vermelho somente para custo / conotação negativa.
  - Cabeçalho e moldura em azuis escuros, destaques em Blip Action, balões neutros legíveis com acento azul na coluna `enxuto`, cantos arredondados e tipografia sans do sistema (ou empacotada no build, **sem CDN** para funcionar 100% offline).
  - Visual genérico de chat (sem logo/marca do WhatsApp) e rodapé declarando **projeto independente de estudo, sem afiliação com a Blip**.
  - Otimizado para **tela compartilhada em notebook**: fonte grande, contraste alto, sem animação além do essencial.
- **Layout (de cima para baixo):**
  1. **Cabeçalho:** nome **Enxuto**, `ProviderBadge` discreto (`offline`, `groq`, etc.) e linha de premissa visível (tarifas Meta vigentes 01/10/2026 + premissa de cota das 1.000 gratuitas já excedida + fonte do câmbio).
  2. **Entrada + `QuestionChips`:** campo de pergunta + 4 ou 5 chips clicáveis com perguntas reais da base (troca de tamanho, rastreio, Pix, cupom, carrinho) + chip *off-topic* para demonstrar o Portão RAG (e chip de pedido/estoque quando Etapa 7b estiver ativa).
  3. **Duas colunas lado a lado (`ChatColumn`):** **Verboso** à esquerda e **Enxuto** à direita, com balões (`MessageBubble`) com horário, fontes usadas (`fontes_usadas`), selo de **Portão RAG (custo de geração zero)** quando `encontrou=false`, selo discreto **"PII mascarado"** quando `pii_mascarado=true`, e selo **"consultou via MCP"** quando `usou_mcp=true`.
  4. **Cartão de métricas (`MetricsCard`)** abaixo de cada coluna: número de mensagens, custo em USD e BRL e tokens estimados do LLM.
  5. **Faixa de economia (`SavingsBanner`):** percentual e valores (USD e BRL) economizados pelo modo `enxuto`.

### 2.3 Contrato JSON da API (`POST /compare`)

- **Request:**
  ```json
  { "pergunta": "Comprei um vestido e ficou grande, como faço para trocar?" }
  ```
- **Response:**
  ```json
  {
    "encontrou": true,
    "fontes_usadas": ["troca-de-tamanho.md"],
    "provider": "offline",
    "usd_to_brl": 5.80,
    "cambio_fonte": "configurado",
    "usou_mcp": false,
    "pii_mascarado": false,
    "verboso": {
      "mensagens": ["...", "...", "...", "..."],
      "custo_usd": 0.0272,
      "custo_brl": 0.1578,
      "tokens_estimados": 0
    },
    "enxuto": {
      "mensagens": ["..."],
      "custo_usd": 0.0068,
      "custo_brl": 0.0394,
      "tokens_estimados": 0
    },
    "economia": {
      "percentual": 75.0,
      "usd": 0.0204,
      "brl": 0.1183
    }
  }
  ```

### 2.4 Orquestração com LangGraph (`enxuto/graph.py`, Etapa 5)

- Entra **depois** do núcleo estar pronto e testado (Etapas 1–4), sem alterar o comportamento validado pelos seams.
- **Grafo de estados pequeno, tipado (`TypedDict`) e explícito:**
  `retrieval` → **aresta condicional (Portão RAG)** → `geracao` (`verboso` / `enxuto`) ou `nao_encontrou` → `medicao_custo`.
  *(Na Etapa 7a, ganha o nó inicial determinístico `mask_pii` antes do retrieval; na Etapa 7b, ganha o nó opcional `mcp_tool` para perguntas de ação.)*
- **Separação de responsabilidades:** os nós apenas chamam as funções puras já testadas (`pii`, `retrieval`, `agent`/`providers`, `pricing`); o grafo orquestra o fluxo sem esconder regra de negócio.
- **Sem persistência nem checkpointer** no MVP.

### 2.5 Camadas Opcionais da Etapa 7 (`7a` PII + `7b` MCP)

- **Etapa 7a — Mascaramento de PII (`enxuto/pii.py`, barato e sem dependências extras):**
  - Nó determinístico executado na entrada (antes do retrieval e antes de qualquer chamada de LLM), mascarando **CPF** (`[CPF]`), **cartão de crédito** (`[CARTAO]`), **e-mail** (`[EMAIL]`) e **telefone** (`[TELEFONE]`) via regex em Python puro.
  - Preserva códigos de pedido padronizados com prefixo (ex.: `AUR-1042`) para não gerar falso positivo caso a Etapa 7b (MCP) esteja ativa.
  - Espelha a boa prática do Blip Studio de nunca expor dado sensível aberto ao LLM (LGPD / verticais reguladas / EU AI Act).
- **Etapa 7b — Ferramentas via MCP (`mcp_server/loja_tools.py`, primeiro corte se o tempo apertar):**
  - Servidor MCP local via `stdio` chamado **`loja-tools`** com duas ferramentas sobre dados 100% fictícios da Loja Aurora:
    - `consultar_pedido(codigo_pedido)` — status e rastreio fictícios (códigos no padrão `AUR-XXXX`).
    - `verificar_estoque(produto, tamanho)` — disponibilidade fictícia.
  - Contraste da demo: modo `verboso` narra cada passo em mensagens separadas (*"Vou consultar..."*, *"Achei!"*, *"Segue o rastreio..."*); modo `enxuto` consulta e entrega tudo em **1 mensagem**. Front exibe selo **"consultou via MCP"**.
  - **Fallback resiliente:** se o servidor MCP falhar ou cair, as perguntas sobre a base `kb/` continuam funcionando normalmente sem erro.

---

## 3. Commands

Todos os comandos abaixo assumem PowerShell em `D:\Blip\Projeto` com **Python 3.11** e **Node.js 22**:

```powershell
# 1. Preparar ambiente Python (executar 1 vez na Etapa 1)
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Rodar testes TDD enxutos (todos os seams)
.\.venv\Scripts\python.exe -m pytest -v

# 3. Rodar teste focado de uma etapa (exemplo Etapa 1)
.\.venv\Scripts\python.exe -m pytest tests/test_chunking.py -v

# 4. Instalar e compilar o front-end React (Etapa 4)
cd frontend; npm install; npm run build; cd ..

# 5. Desenvolvimento do front-end com hot-reload + proxy para FastAPI (opcional)
# Terminal 1: .\.venv\Scripts\python.exe -m uvicorn enxuto.app:app --reload
# Terminal 2: cd frontend; npm run dev

# 6. Subir a demo completa localmente em 1 comando (após npm run build, 100% offline)
.\.venv\Scripts\python.exe -m uvicorn enxuto.app:app --reload
# Abrir: http://127.0.0.1:8000/compare
```

---

## 4. Project Structure

Cada arquivo tem responsabilidade única e pode ser explicado em **1 frase** na entrevista:

```text
D:\Blip\Projeto\
├── docs/
│   ├── ENXUTO-SPEC.md           # Briefing original v1
│   ├── ENXUTO-SPECv2.md         # Briefing v2 (Front React, LangGraph, MCP)
│   └── ENXUTO-SPEC v3.md        # Briefing v3 (Dossiê de pitch + PII)
│                                # (PDFs de estudo em docs/*.pdf são ignorados pelo .gitignore)
├── kb/
│   └── *.md                     # 16 tópicos curtos e fictícios da Loja Aurora
├── tasks/
│   ├── plan.md                  # Plano técnico SDD (8 etapas + 7a/7b)
│   └── todo.md                  # Checklist executável das etapas
├── enxuto/
│   ├── __init__.py              # Inicialização do pacote enxuto
│   ├── chunking.py              # Lê kb/*.md e divide por parágrafo (≤600 chars, overlap 1)
│   ├── retrieval.py             # BM25 + TF-IDF em Python puro, fusão RRF e Portão RAG
│   ├── providers.py             # Abstração LLM_PROVIDER (offline padrão; groq/openrouter/gemini)
│   ├── agent.py                 # Regras dos modos verboso/enxuto + saída estruturada
│   ├── pricing.py               # Tarifas Meta (01/10/2026), câmbio ao vivo com cache/fallback e economia %
│   ├── graph.py                 # Orquestração explícita em LangGraph sobre o núcleo testado (Etapa 5)
│   ├── pii.py                   # Mascaramento determinístico de PII via regex (Etapa 7a)
│   └── app.py                   # API FastAPI (/compare JSON) + serviço estático de frontend/dist/
├── mcp_server/                  # Camada opcional (Etapa 7b — primeiro corte se o tempo apertar)
│   ├── loja_tools.py            # Servidor MCP local (stdio) com consultar_pedido e verificar_estoque
│   └── client.py                # Cliente stdio leve com fallback seguro se o servidor cair
├── frontend/                    # Tela de comparação React + Vite + TypeScript + Tailwind (Etapa 4)
│   ├── package.json
│   ├── vite.config.ts
│   └── src/
│       ├── types.ts             # Contrato TypeScript do JSON /compare
│       ├── App.tsx              # Layout principal e chamada à API
│       └── components/
│           ├── ChatColumn.tsx
│           ├── MessageBubble.tsx
│           ├── MetricsCard.tsx
│           ├── SavingsBanner.tsx
│           ├── QuestionChips.tsx
│           └── ProviderBadge.tsx
├── tests/
│   ├── test_chunking.py         # Seam 1: load_and_chunk_kb
│   ├── test_retrieval.py        # Seam 2: Retriever.search + calibração empírica do Portão RAG
│   ├── test_agent.py            # Seam 3: Agent.reply (mantido intacto após LangGraph na Etapa 5)
│   ├── test_pricing.py          # Seam 4: calculate_cost + economia % + fallback de câmbio
│   ├── test_compare.py          # Seam 5: POST /compare e GET /compare via TestClient
│   ├── test_pii.py              # Seam 6a (Etapa 7a): mascaramento de PII + preservação de códigos AUR-XXXX
│   └── test_mcp.py              # Seam 6b (Etapa 7b opcional): loja-tools + fallback se cair
├── .env.example                 # Modelo seguro de env vars (sem chaves reais)
├── .gitignore                   # Bloqueia .env, .venv, __pycache__, *.pyc, node_modules, dist, docs/*.pdf
├── requirements.txt             # Dependências Python enxutas
├── SPEC.md                      # Esta especificação (fonte de verdade SDD V3)
└── README.md                    # História do projeto, arquitetura e roteiro de demo (2 min)
```

---

## 5. Ordem de Construção (8 Etapas, com 7a e 7b separados)

1. **Etapa 1:** Ambiente `.venv` (Python 3.11) + `requirements.txt` + Base de conhecimento (`kb/`) + `enxuto/chunking.py`.
2. **Etapa 2:** Retrieval híbrido em Python puro (`enxuto/retrieval.py`) + calibração empírica de `LOCAL_TFIDF_THRESHOLD` + Portão RAG.
3. **Etapa 3:** Os dois modos do agente (`verboso` e `enxuto`) + provider `offline` em fluxo direto e simples (`enxuto/providers.py`, `enxuto/agent.py`).
4. **Etapa 4:** Medidor de custo + câmbio com fallback (`enxuto/pricing.py`) + API `/compare` (`enxuto/app.py`) + front-end React/Vite/TS/Tailwind (`frontend/`).
5. **Etapa 5:** Orquestração com **LangGraph** (`enxuto/graph.py`) sobre o núcleo já testado, sem mudar comportamento (validado pelos mesmos testes dos seams).
6. **Etapa 6:** Providers ao vivo (`groq` primeiro, depois `openrouter` e `gemini`) atrás da mesma abstração.
7. **Etapa 7 *(camadas opcionais)*:**
   - **7a — Mascaramento de PII** (`enxuto/pii.py` + nó inicial no grafo + selo no front): barato, zero dependência, quase garantido.
   - **7b — MCP `loja-tools`** (`mcp_server/loja_tools.py` + nó de ferramenta + selo `"consultou via MCP"` + fallback): **primeiro corte se o tempo apertar**.
8. **Etapa 8:** `README.md` com história do projeto, dados do dossiê/Qualidade das Conversas, arquitetura explicável e roteiro de demo de 2 minutos.

---

## 6. Code Style & Testing Strategy (TDD Enxuto)

- **Estilo:** Python 3.11 tipado (`dataclass`, `TypedDict`), funções curtas, comentários curtos em português onde a decisão não for óbvia, zero abstração desnecessária. No front, TypeScript estrito tipando o JSON da API e zero regra de negócio no JS.
- **TDD Red → Green estritamente nos seams públicos pré-acordados:**
  1. `enxuto.chunking.load_and_chunk_kb` (`tests/test_chunking.py`)
  2. `enxuto.retrieval.Retriever.search` (`tests/test_retrieval.py`)
  3. `enxuto.agent.Agent.reply` (`tests/test_agent.py`) — reutilizado na Etapa 5 para provar que LangGraph preservou 100% do comportamento
  4. `enxuto.pricing.calculate_cost` (`tests/test_pricing.py`)
  5. `POST /compare` e `GET /compare` (`tests/test_compare.py`)
  6. *(Etapa 7a)* `enxuto.pii.mask_pii` (`tests/test_pii.py`)
  7. *(Etapa 7b opcional)* `mcp_server` / nó MCP + fallback (`tests/test_mcp.py`)
- **Volume alvo:** ~14–20 testes curtos e legíveis no total, zero suíte inchada. Chamadas externas (providers ao vivo e API de câmbio) sempre testadas sem rede via `httpx.MockTransport`.

---

## 7. Boundaries & Versionamento Git/GitHub

### Always do
- Antes de cada arquivo, explicar em 2–3 linhas o que ele faz e o porquê; depois do código, informar o comando exato ou pergunta de exemplo para testar a etapa.
- Uma etapa por vez: só avançar após testes passando.
- Commit claro ao final de cada etapa na branch `main` (repositório público `https://github.com/lcs-rg/enxuto`).
- Dados 100% fictícios (**Loja Aurora**) e sem qualquer logo/mascote da Blip ou WhatsApp.

### Ask first
- Qualquer mudança de arquitetura, adição de biblioteca fora das camadas acordadas ou mudança no contrato JSON do `/compare`.
- Decisão de executar ou cortar a Etapa 7b (MCP) dependendo do prazo das entrevistas.

### Never do
- **NUNCA** commitar `.env`, chaves de API (`GROQ_API_KEY`, `OPENROUTER_API_KEY`, `GEMINI_API_KEY`), PAT do GitHub, `node_modules/` nem arquivos privados `docs/*.pdf`.
- **NUNCA** usar CDN externa de fonte/CSS que quebre a demo sem internet.
- **NUNCA** usar logo, mascote ou marca da Blip ou do WhatsApp (nem inventar dados de empresas reais).
- **NUNCA** adicionar persistência/checkpointer no LangGraph, banco de dados, autenticação ou deploy.

---

## 8. Success Criteria (Critério de Pronto)

- [ ] Roda localmente com 1 comando (`uvicorn enxuto.app:app --reload`) servindo a tela React `/compare` 100% offline.
- [ ] Pergunta da base exibe ~4 mensagens (`US$ 0,0272`) no `verboso` vs 1 mensagem (`US$ 0,0068`, ~75% de economia) no `enxuto`, com métricas em USD/BRL, tokens, fontes usadas e `ProviderBadge`.
- [ ] Pergunta fora de escopo cai no Portão RAG (aresta condicional no grafo), exibe selo de custo de geração zero e não chama modelo.
- [ ] Calibração empírica de `LOCAL_TFIDF_THRESHOLD` registrada ao lado de `PROD_EMBEDDING_THRESHOLD = 0.70`.
- [ ] LangGraph orquestra o fluxo sem alterar nenhum comportamento validado nos seams.
- [ ] *(Etapa 7a)* Dados sensíveis (CPF, cartão, e-mail, telefone) são mascarados antes do retrieval/LLM sem mascarar códigos `AUR-XXXX`.
- [ ] *(Etapa 7b opcional)* Pergunta de ação aciona `loja-tools` via MCP, mostra contraste narrado vs 1 mensagem com selo `"consultou via MCP"`, e degrada sem erro se o servidor cair.
- [ ] Todos os testes dos seams passam com `.\.venv\Scripts\python.exe -m pytest -v` e cada arquivo é explicável em 1 frase.

---

## 9. Out of Scope (Deferred — V2 Backlog)

- Banco de dados, `pgvector` e embeddings densos em produção (Vertex AI / Gemini Embeddings).
- Persistência e checkpointer no LangGraph.
- Autenticação, login, histórico de perguntas, tela de configurações, responsivo mobile elaborado e deploy em nuvem.
- Integração real com WhatsApp Cloud API ou plataforma Blip.
- Uso de logo ou mascote da Blip ou do WhatsApp.
