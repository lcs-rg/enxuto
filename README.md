# Enxuto

> **Tratar a *mensagem* como unidade de custo, não só o token — e projetar o agente para resolver com o menor número de mensagens sem perder a resposta.**

Protótipo funcional de um agente de atendimento estilo WhatsApp para a loja fictícia **Loja Aurora** (moda e acessórios), comparando lado a lado um agente **verboso** (~4 mensagens) contra um agente **enxuto** (1 mensagem direta + fonte + próxima ação) sobre a mesma base de conhecimento. Funciona **100% offline e sem chave de API** por padrão, com suporte opcional a LLMs ao vivo (`groq`, `openrouter`, `gemini`) e câmbio USD/BRL ao vivo com fallback automático.

---

## Prova Visual (Telas Reais)

### 1. Comparação lado a lado — Verboso (4 msgs) vs. Enxuto (1 msg) · 75% de economia
![Comparação Verboso 4 mensagens vs Enxuto 1 mensagem com faixa de 75% de economia](docs/screenshots/comparacao-troca-75.png)

### 2. Ação via servidor MCP local (`loja-tools`) com selo e códigos exatos
![Consulta de pedido via MCP com selo Consultou via MCP e economia de 75%](docs/screenshots/acao-mcp-pedido.png)

### 3. Portão RAG — Pergunta fora de escopo bloqueada antes do LLM (0 tokens)
![Portão RAG bloqueando pergunta fora de escopo com zero tokens de geração](docs/screenshots/portao-rag-fora-escopo.png)

---

## Por que o Enxuto existe

- Desde **01/07/2025**, a Meta passou a cobrar **por mensagem entregue** no WhatsApp Business Platform (não mais por janela de 24h).
- Desde **01/10/2026**, mensagens de atendimento (**service**) também são cobradas à tarifa de *utility* após as **1.000 gratuitas/número/mês**.
- **Tarifas Meta no Brasil (01/10/2026, USD/mensagem):**
  - `service` / `utility` / `authentication`: **US$ 0,0068** *(na Espanha, mercado de expansão europeia: **US$ 0,0200**, quase 3× o Brasil)*
  - `marketing`: **US$ 0,0625**
- Um agente verboso que quebra a resposta em **4 mensagens** (`US$ 0,0272`) contra **1 mensagem** no modo enxuto (`US$ 0,0068`) multiplica em **4×** o custo direto do cliente — **75% de economia imediata** antes mesmo de contar tokens de LLM.
- No índice **Qualidade das Conversas** da Blip, **Relevância (peso 4)** e **Resolução (peso 3)** somam **70% da nota**, enquanto **Fluência** pesa apenas **10%**. O Enxuto otimiza exatamente o que a métrica premia (e reflete o valor *Blip.Efficient/Simple*).

---

## Como rodar localmente (100% offline, sem chave de API)

Pré-requisitos: **Python 3.11** e **Node.js 20+**.

### Windows (PowerShell)

```powershell
# 1. Criar ambiente virtual e instalar dependências Python
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Compilar o front-end React (gerado em frontend/dist/ e servido pelo FastAPI)
cd frontend; npm install; npm run build; cd ..

# 3. Subir a aplicação em 1 comando (modo offline por padrão)
.\.venv\Scripts\python.exe -m uvicorn enxuto.app:app --reload
```

### Linux / macOS

```bash
python3.11 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
(cd frontend && npm install && npm run build)
./.venv/bin/python -m uvicorn enxuto.app:app --reload
```

Abra **`http://127.0.0.1:8000/compare`** no navegador e clique nos chips de exemplo (ou digite qualquer pergunta da base ou fora de escopo).

### Opcional: ativar provider ao vivo (`groq`, `openrouter`, `gemini`)

Copie `.env.example` para `.env` (ignorado pelo Git) e preencha apenas o provider desejado:

```env
LLM_PROVIDER=groq
GROQ_API_KEY=sua-chave-aqui
```

Os modelos padrão podem ser trocados por variável de ambiente (`GROQ_MODEL`, `OPENROUTER_MODEL`, `GEMINI_MODEL`) sem alterar código. Se a internet cair durante a apresentação, tanto o provider quanto o câmbio degradam automaticamente para o modo offline sem quebrar a tela.

---

## Arquitetura (Grafo LangGraph + RAG Híbrido em Python Puro)

```mermaid
flowchart TD
    S(["START"]) --> PII["mask_pii\n(enxuto/pii.py — CPF, cartão, e-mail, telefone)"]
    PII -. "ação (pedido/estoque)" .-> MCP["mcp_tool\n(mcp_server/loja_tools.py via stdio)"]
    PII -. "política / dúvida" .-> RET["retrieval\n(enxuto/retrieval.py — BM25 + TF-IDF + RRF, TOP_K=3)"]
    MCP -. "sucesso" .-> GMCP["geracao_mcp\n(verboso narra passos vs enxuto 1 msg)"]
    MCP -. "fallback se cair" .-> RET
    RET -. "score ≥ 0,15 (on-topic)" .-> GEN["geracao\n(enxuto/agent.py + providers.py)"]
    RET -. "score < 0,15 (Portão RAG)" .-> NF["nao_encontrou\n(resposta fixa, 0 tokens, sem chamar LLM)"]
    GMCP --> COST["medicao_custo\n(enxuto/pricing.py — USD/BRL + economia %)"]
    GEN --> COST
    NF --> COST
    COST --> E(["END"])
```

### Cada arquivo explicado em 1 frase

| Arquivo | Papel em 1 frase |
| :--- | :--- |
| [`kb/*.md`](kb/) | 37 tópicos curtos e 100% fictícios da Loja Aurora (identidade da assistente, boas-vindas, políticas, serviços, catálogo e cuidados de lavagem). |
| [`enxuto/chunking.py`](enxuto/chunking.py) | Lê os arquivos de `kb/` e divide por parágrafo respeitando 600 caracteres com overlap de 1 unidade. |
| [`enxuto/retrieval.py`](enxuto/retrieval.py) | Implementa BM25 (`k1=1.2, b=0.75`), TF-IDF cosseno e fusão RRF (`k=60`, `TOP_K=3`) em Python puro com Portão RAG. |
| [`enxuto/pii.py`](enxuto/pii.py) | Mascara CPF, cartão, e-mail e telefone via regex determinística antes do retrieval/LLM preservando códigos `AUR-XXXX`. |
| [`enxuto/providers.py`](enxuto/providers.py) | Abstrai `LLM_PROVIDER` (`offline` padrão + `groq`, `openrouter`, `gemini` via `httpx`) com transparência de `"offline (fallback)"` em falhas. |
| [`enxuto/agent.py`](enxuto/agent.py) | Define a saída estruturada `{resposta, encontrou, fontes_usadas}`, os modos `verboso`/`enxuto` e a sanitização anti-alucinação de fontes. |
| [`enxuto/pricing.py`](enxuto/pricing.py) | Centraliza tarifas Meta Brasil (01/10/2026), cálculo de economia % e câmbio USD/BRL ao vivo com cache e fallback. |
| [`enxuto/graph.py`](enxuto/graph.py) | Orquestra o fluxo em um `StateGraph` explícito do LangGraph conectando PII, MCP com guardião factual de códigos/números, retrieval, Portão RAG e custo. |
| [`mcp_server/loja_tools.py`](mcp_server/loja_tools.py) | Servidor MCP local via `stdio` (`loja-tools`) com `consultar_pedido` (6 pedidos fictícios) e `verificar_estoque` (14 SKUs). |
| [`mcp_server/client.py`](mcp_server/client.py) | Cliente MCP via `stdio` com detecção de intenção de ação, timeout curto e fallback transparente para a KB caso o servidor caia. |
| [`enxuto/app.py`](enxuto/app.py) | Expõe `POST /compare` (com rate limit por IP), `GET /health` e serve o build estático do front-end React em `/` e `/compare`. |
| [`frontend/src/`](frontend/src/) | Tela React + TypeScript + Tailwind com 7 componentes pequenos (`App`, `ChatColumn`, `MessageBubble`, `MetricsCard`, `SavingsBanner`, `QuestionChips`, `ProviderBadge`), sem CDN e sem regra de negócio no JS. |
| [`Dockerfile`](Dockerfile) | Build multi-stage (Node 22 + Python 3.11 slim, usuário não-root, `${PORT:-7860}`) empacotando toda a demo em 1 container. |
| [`render.yaml`](render.yaml) | Blueprint de deploy gratuito em 1 clique no Render (`runtime: docker`, health check em `/health` e variáveis padrão). |
| [`tests/`](tests/) | Suíte enxuta de TDD (66 testes) cobrindo exclusivamente os seams públicos, regressão de chips/identidade/fontes, guardião factual MCP, rate limit e fallback. |

---

## Calibração Empírica do Portão RAG (TF-IDF local vs. Embeddings densos)

Em produção (como no chatbot que construí na MC1 com embeddings densos Vertex AI + `pgvector`), a similaridade de cosseno *on-topic* fica em `~0,77–0,81` contra `~0,57–0,63` *off-topic*, por isso o piso de produção é **`PROD_EMBEDDING_THRESHOLD = 0.70`** (documentado em [`enxuto/retrieval.py`](enxuto/retrieval.py)).

Como este MVP usa **TF-IDF esparso em Python puro** como *stand-in* local sem rede nem GPU, o cosseno opera em uma escala numérica diferente. Em vez de chutar um número, calibramos **`LOCAL_TFIDF_THRESHOLD = 0.15`** empiricamente sobre os **37 tópicos / 75 chunks** de `kb/` com perguntas fraseadas como cliente real (incluindo saudações e perguntas de identidade/função):

| Bateria de Calibração (37 tópicos / 75 chunks) | Mínimo | Máximo | Resultado |
| :--- | :---: | :---: | :---: |
| **On-topic (saudações, função da assistente, políticas, serviços e catálogo)** | `0.1552` | `0.5495` | **100% Top-1 corretos** |
| **Off-topic (12 perguntas, incl. "Quem descobriu o Brasil?", "pneu furado" e "ações na bolsa")** | `0.0000` | `0.1433` | **12/12 barrados no Portão RAG** |

---

## Decisões & Trade-offs para Defender na Entrevista

- **Por que `POST /compare` executa o grafo duas vezes?** Apenas na tela de comparação, para gerar `verboso` e `enxuto` de forma independente sobre a mesma pergunta. Em produção, roda **uma única vez** no modo `enxuto`.
- **Por que perguntas fora de escopo exibem `0%` de economia de mensagem?** Porque nos dois modos o Portão RAG envia a mesma resposta fixa de 1 mensagem ("não encontrei"). O ganho ali é honesto e explícito: **0 tokens de geração** (nenhuma chamada ao LLM).
- **Por que Python puro em vez de `scikit-learn` / `rank-bm25`?** Permite explicar a fórmula exata de BM25, TF-IDF (com IDF suavizado penalizando termos OOV) e RRF linha a linha na entrevista, com instalação instantânea.
- **Privacidade por padrão (`mask_pii`):** tanto o grafo quanto o fluxo direto mascaram CPF, cartão, e-mail e telefone antes do retrieval/LLM, espelhando boas práticas de privacidade (Blip Studio / LGPD / EU AI Act).

- **Guardião factual determinístico no MCP com LLM ao vivo:** quando `LLM_PROVIDER=groq` está ativo, a Groq redige a resposta sobre o JSON real do MCP (`consultar_pedido` / `verificar_estoque`), mas um validador determinístico verifica se o código do pedido (`AUR-XXXX`), rastreio e quantidades aparecem exatos; se o modelo omitir ou alterar qualquer número, cai automaticamente no template determinístico e marca `"offline (fallback)"`.
- **Proteção para deploy público:** `POST /compare` aplica rate limit em memória por IP (`RATE_LIMIT_PER_MINUTE=20`, respeitando `X-Forwarded-For`), devolvendo HTTP `429` sem depender de banco de dados.

---

## Container Docker & Deploy Gratuito (Render / Hugging Face Spaces)

### Rodar tudo em 1 container localmente

```powershell
# Build da imagem multi-stage (React + FastAPI + LangGraph + KB + MCP stdio)
docker build -t enxuto:latest .

# Subir 100% offline na porta 7860
docker run --rm -p 7860:7860 enxuto:latest

# Ou subir com Groq ao vivo usando seu .env local (nunca commitado)
docker run --rm -p 7860:7860 --env-file .env enxuto:latest
```
Abra **`http://127.0.0.1:7860/compare`**.

### Deploy gratuito no Render via Blueprint (`render.yaml`)

O arquivo [`render.yaml`](render.yaml) configura o Web Service Docker gratuito com deploy automático a cada push na `main` e health check em `/health`:

1. Acesse [dashboard.render.com](https://dashboard.render.com/) → **New + → Blueprint** e conecte este repositório (`lcs-rg/enxuto`).
2. Na tela de criação, informe apenas o secret `GROQ_API_KEY` (`sync: false` no Blueprint — nunca commitado no Git).
3. Clique em **Apply** e aguarde o build do container; ao finalizar, abra `https://<seu-servico>.onrender.com/compare`.

*(Nota: no plano gratuito do Render, a instância entra em repouso após 15 min sem tráfego e leva ~30–50s no primeiro acesso para acordar.)*

### Alternativa: Deploy automático no Hugging Face Spaces (GitHub Actions)

O workflow [`.github/workflows/deploy-hf-space.yml`](.github/workflows/deploy-hf-space.yml) roda `pytest -v` em todo push na `main` e sincroniza automaticamente para o Hugging Face Space injetando o frontmatter YAML **somente no Space** (mantendo este `README.md` do GitHub limpo), para contas com cota `cpu-basic` habilitada para Docker Spaces:

1. Crie um Space Docker gratuito em `https://huggingface.co/new-space` (SDK: **Docker**, template: Blank).
2. No Space (**Settings → Variables and secrets**), adicione `LLM_PROVIDER=groq` (Variable) e `GROQ_API_KEY` (Secret).
3. No repositório GitHub (**Settings → Secrets and variables → Actions**), cadastre `HF_TOKEN` (token Write do Hugging Face) e `HF_SPACE_REPO` (ex.: `seu-usuario/enxuto`).

---

## Testes (TDD Enxuto)

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Roteiro de Demo de 2 Minutos

1. **Dor (20s):** *"Desde 01/10/2026, cada resposta de atendimento no WhatsApp custa US$ 0,0068 no Brasil depois das 1.000 gratuitas — e US$ 0,0200 na Espanha. Um agente verboso que manda 4 balões multiplica o custo do cliente antes mesmo dos tokens de LLM."*
2. **Demo ao vivo (60s):** abrir `http://127.0.0.1:8000/compare` (100% offline):
   - Clicar em **Troca de tamanho**: mostrar **4 mensagens / US$ 0,0272** no Verboso contra **1 mensagem / US$ 0,0068** no Enxuto (**75% de economia**), mesma informação e mesma fonte (`troca-de-tamanho.md`).
   - Clicar em **Fora de escopo (Portão RAG)**: mostrar o Portão RAG barrando antes do modelo com **0 tokens de geração**.
   - *(Bônus MCP & Governança)* Clicar em **Pedido AUR-1042 (MCP)** para mostrar o selo **"Consultou via MCP"** (verboso narrando cada etapa em 4 msgs vs enxuto em 1 msg) ou enviar um CPF fictício para exibir **"PII mascarado antes do LLM"**.
3. **Arquitetura (30s):** *"É o mesmo padrão que construí em produção na MC1 — RAG híbrido com BM25 + busca semântica fundidos por RRF, limiar calibrado, Portão RAG e saída estruturada — aqui orquestrado em LangGraph com mascaramento de PII na entrada. E conversa direto com o índice de Qualidade das Conversas de vocês: Relevância e Resolução valem 70% da nota, Fluência só 10%."*
4. **Próximo passo (10s):** *"Em produção, trocar TF-IDF por embeddings densos + pgvector (piso 0,70) e acompanhar taxa de resolução em 1 mensagem, taxa de reabertura e custo por conversa resolvida."*

---

## Documentação do Processo SDD

- Especificação formal: [`SPEC.md`](SPEC.md)
- Briefing original: [`docs/ENXUTO-SPEC.md`](docs/ENXUTO-SPEC.md)
- Plano técnico e checklist: [`tasks/plan.md`](tasks/plan.md) e [`tasks/todo.md`](tasks/todo.md)

> *Projeto independente de estudo, sem afiliação com a Blip ou com a Meta. Todos os dados, políticas e exemplos da **Loja Aurora** são 100% fictícios.*
