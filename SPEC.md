# Spec: Enxuto — V1

> Fonte de verdade do projeto **Enxuto** (MVP de entrevista para o Programa de Estágio Tech.AI da Blip).
> Briefing original preservado integralmente em [`docs/ENXUTO-SPEC.md`](docs/ENXUTO-SPEC.md).
> **Regra soberana:** clareza vale mais que sofisticação. Se o Lucas não conseguir explicar uma decisão de código na entrevista, ela não entra.

---

## 1. Objective

Construir um MVP local e legível de um agente de atendimento estilo WhatsApp para uma loja fictícia de e-commerce (**Loja Aurora** — moda e acessórios; zero marcas ou dados reais), demonstrando na prática a tese:

> **Tratar a *mensagem* como unidade de custo, não só o token, e projetar o agente para resolver com o menor número de mensagens sem perder a resposta.**

### Dor de Negócio (WhatsApp Business Platform — Brasil)

- Desde **01/07/2025**, a Meta cobra **por mensagem entregue** no WhatsApp, não mais por conversa de 24h.
- Desde **01/10/2026**, respostas de atendimento (**service messages**) também passam a ser cobradas à tarifa de utility após as **1.000 gratuitas por número/mês**.
- **Tarifas Meta no Brasil** (lista de 01/10/2026, USD por mensagem entregue — fontes: 360dialog.com e bigin.com, verificadas em 11/12/2026):
  - `marketing`: **US$ 0,0625**
  - `utility` / `authentication` / `service`: **US$ 0,0068**
- **Premissa da demo:** o número já ultrapassou a cota de 1.000 mensagens de serviço gratuitas no mês, portanto toda resposta enviada é cobrada.

### Comparação Central (Mesma Pergunta, Mesma Base)

| Modo | Comportamento Esperado | Custo Meta Típico (service) |
| :--- | :--- | :---: |
| **`verboso`** | Responde com saudação, contexto expandido, confirmações intermediárias e perguntas de *follow-up*, quebrando a resposta em ~4 mensagens (comportamento típico de agente sem controle de mensagens). | ~4 msgs × US$ 0,0068 = **US$ 0,0272** |
| **`enxuto`** | Responde em **1 única mensagem**: resposta direta + fonte + próxima ação; só pergunta de volta se a informação for indispensável. | 1 msg × US$ 0,0068 = **US$ 0,0068** (~75% de economia) |

### Experiência de Comparação (`/compare`)

Uma página simples em `/compare` permite enviar uma pergunta e visualizar lado a lado (`verboso` vs `enxuto`):
- Mensagens enviadas (lista de balões/mensagens e contagem total)
- Custo Meta estimado em **USD** e **BRL** (câmbio configurável via variável de ambiente/parâmetro)
- Tokens estimados do LLM (0 quando o portão RAG barra ou em modo offline com transparência)
- Economia percentual do modo `enxuto` em relação ao `verboso`
- Fontes efetivamente utilizadas (`fontes_usadas`) e status do portão RAG (`encontrou`)

---

## 2. Tech Stack & Arquitetura Decidida

- **Linguagem & Runtime:** Python **3.11** (ambiente isolado via `venv` padrão em `.venv/`).
- **Dependências enxutas (`requirements.txt`):**
  - `fastapi` — API HTTP e endpoint `/compare`
  - `uvicorn` — servidor ASGI local
  - `httpx` — chamadas HTTP aos providers ao vivo (`groq`, `openrouter`, `gemini`) e suporte ao `TestClient`
  - `python-dotenv` — leitura opcional de `.env` local (nunca versionado)
  - `pytest` — execução dos testes enxutos de TDD
- **Base de conhecimento (`kb/`):** 15 a 20 arquivos `.md` curtos da **Loja Aurora** cobrindo jornada de e-commerce: troca e devolução, troca de tamanho, prazos de entrega, frete grátis, rastreio de pedido, pagamento e Pix, parcelamento no cartão, cupom de desconto, recuperação de carrinho, cancelamento, reembolso/estorno, garantia/defeito, guia de medidas, horário de atendimento, retirada/endereço incorreto, nota fiscal, etc. (100% fictício).
- **Chunking (`enxuto/chunking.py`):**
  - Por parágrafo, limite máximo de **600 caracteres**, com **overlap de 1 unidade** (último parágrafo/segmento do chunk anterior).
- **Retrieval Híbrido em Python Puro (`enxuto/retrieval.py`):**
  - **Sem `rank-bm25` e sem `scikit-learn`** — matemática implementada em Python puro para ser 100% legível e explicável na entrevista.
  - **BM25** (`k1 = 1.2`, `b = 0.75`) + **TF-IDF** com similaridade de cosseno como *stand-in* local dos embeddings densos.
  - **Fusão por RRF** (`k = 60`), retornando `TOP_K = 3`.
  - **Nota de produção no código:** anotar explicitamente que em produção o TF-IDF local é substituído por embeddings densos reais + `pgvector` (como no chatbot da MC1).
- **Portão RAG & Calibração de Limiar (`enxuto/retrieval.py`):**
  - Manter `PROD_EMBEDDING_THRESHOLD = 0.70` documentado no código como referência da calibração em produção com embeddings densos (MC1: *on-topic* `~0,77–0,81` vs *off-topic* `~0,57–0,63`).
  - Como o cosseno de TF-IDF esparso opera em escala numérica diferente da de embeddings densos, calibrar `LOCAL_TFIDF_THRESHOLD` **empiricamente na Etapa 2** utilizando um conjunto de perguntas *on-topic* e *off-topic* sobre a base `kb/`, registrando os scores observados em comentário/documentação.
  - O **Portão RAG** usa `LOCAL_TFIDF_THRESHOLD`: se nenhum trecho atingir o piso, o agente **não chama nenhum modelo** e retorna a mensagem fixa de "não encontrei" (`encontrou = False`, `fontes_usadas = []`, 0 tokens de geração). Vale para todos os providers (`offline`, `groq`, `openrouter`, `gemini`).
- **Saída Estruturada (`enxuto/agent.py`):**
  - Contrato obrigatório do agente: `{ "resposta": list[str], "encontrou": bool, "fontes_usadas": list[str] }` (onde cada item de `resposta` representa 1 mensagem enviada no WhatsApp — ~3–4 itens no modo `verboso` e 1 item no modo `enxuto`).
  - As fontes exibidas são estritamente as que o agente marcou como usadas em `fontes_usadas`.
- **Abstração de Provider LLM (`enxuto/providers.py`) via `LLM_PROVIDER`:**
  - `offline` *(padrão)*: monta a resposta diretamente a partir dos trechos recuperados sem rede e sem chave de API.
  - `groq` (primeiro provider ao vivo), `openrouter`, `gemini`: geração ao vivo que reescreve a resposta respeitando estritamente os trechos recuperados e o modo (`verboso` vs `enxuto`).
  - Chaves lidas exclusivamente de variáveis de ambiente (`GROQ_API_KEY`, `OPENROUTER_API_KEY`, `GEMINI_API_KEY`).
- **Medidor de Custo (`enxuto/pricing.py`):**
  - Isolado em arquivo próprio com a tabela de tarifas Meta Brasil (01/10/2026) centralizada e fácil de atualizar, conversão USD→BRL com câmbio configurável (`USD_TO_BRL`, padrão ex.: `5.80`) e cálculo de economia percentual.

---

## 3. Commands

Todos os comandos abaixo assumem PowerShell no diretório `D:\Blip\Projeto` com **Python 3.11** (verificado localmente como `python` → `Python 3.11.15`):

```powershell
# Criar e preparar o ambiente virtual (executar 1 vez na Etapa 1)
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Rodar a suíte enxuta de testes TDD (todos os 5 seams)
.\.venv\Scripts\python.exe -m pytest -v

# Rodar teste focado de uma única etapa (exemplo Etapa 1)
.\.venv\Scripts\python.exe -m pytest tests/test_chunking.py -v

# Subir o servidor local (modo offline por padrão, sem chave e sem internet)
.\.venv\Scripts\python.exe -m uvicorn enxuto.app:app --reload

# Abrir a tela de comparação no navegador
# http://127.0.0.1:8000/compare
```

---

## 4. Project Structure

Cada arquivo tem uma responsabilidade única e pode ser explicado em **uma frase** na entrevista:

```text
D:\Blip\Projeto\
├── docs/
│   └── ENXUTO-SPEC.md         # Briefing original imutável escrito pelo Lucas
├── kb/
│   └── *.md                   # 15 a 20 tópicos curtos e fictícios da Loja Aurora
├── tasks/
│   ├── plan.md                # Plano técnico (gerado na Fase 2 após aprovação da SPEC)
│   └── todo.md                # Checklist das etapas (gerado na Fase 3)
├── enxuto/
│   ├── __init__.py            # Inicialização do pacote enxuto
│   ├── chunking.py            # Lê kb/*.md e divide por parágrafo (≤600 chars, overlap 1)
│   ├── retrieval.py           # BM25 + TF-IDF em Python puro, fusão RRF e Portão RAG
│   ├── providers.py           # Abstração LLM_PROVIDER (offline padrão; groq/openrouter/gemini)
│   ├── agent.py               # Orquestra retrieval + portão RAG + modos verboso/enxuto + saída estruturada
│   ├── pricing.py             # Tabela de tarifas Meta (01/10/2026), conversão BRL e economia %
│   └── app.py                 # API FastAPI e página HTML simples /compare lado a lado
├── tests/
│   ├── test_chunking.py       # Seam 1: load_and_chunk_kb
│   ├── test_retrieval.py      # Seam 2: Retriever.search + calibração empírica do Portão RAG
│   ├── test_agent.py          # Seam 3: Agent.reply (verboso vs enxuto + portão RAG)
│   ├── test_pricing.py        # Seam 4: calculate_cost (USD, BRL e economia %)
│   └── test_compare.py        # Seam 5: endpoint /compare via TestClient
├── .env.example               # Modelo seguro de variáveis de ambiente (sem chaves reais)
├── .gitignore                 # Bloqueia .env, .venv, __pycache__, *.pyc e caches
├── requirements.txt           # Dependências mínimas (fastapi, uvicorn, httpx, python-dotenv, pytest)
├── SPEC.md                    # Esta especificação (fonte de verdade SDD V1)
└── README.md                  # História do projeto, setup em 1 comando e roteiro de demo (2 min)
```

---

## 5. Code Style

- **Simples, tipado e legível:** type hints padrão do Python 3.11 (`list[str]`, `dict[str, float]`, `dataclass`), funções curtas e nomes explícitos em português ou inglês consistente (preferência por nomes de código claros em inglês/domínio do spec como `verboso`/`enxuto`, `resposta`/`encontrou`/`fontes_usadas`, e comentários curtos em português explicando *por quê*, nunca *o quê*).
- **Zero abstração desnecessária:** nada de classes genéricas de fábrica complexas, camadas de repositório ou frameworks extras.

**Exemplo de referência do estilo esperado:**

```python
from dataclasses import dataclass

# Tarifa Meta Brasil vigente desde 01/10/2026 (USD por mensagem entregue)
SERVICE_MSG_USD = 0.0068


@dataclass(frozen=True)
class CostEstimate:
    messages: int
    meta_cost_usd: float
    meta_cost_brl: float
    estimated_tokens: int


def calculate_cost(messages: int, estimated_tokens: int, usd_to_brl: float = 5.80) -> CostEstimate:
    """Calcula o custo direto de mensagens Meta (service) em USD e BRL."""
    cost_usd = round(messages * SERVICE_MSG_USD, 6)
    cost_brl = round(cost_usd * usd_to_brl, 4)
    return CostEstimate(
        messages=messages,
        meta_cost_usd=cost_usd,
        meta_cost_brl=cost_brl,
        estimated_tokens=estimated_tokens,
    )
```

---

## 6. Testing Strategy (TDD Enxuto nos 5 Seams Pré-Acordados)

Alinhando a skill `tdd` (`mattpocock/skills@tdd`) com a restrição de escopo (*"sem suíte extensa de testes"*):

- **Regra de ouro:** ciclo **Red → Green** em fatias verticais, escrevendo **apenas testes de comportamento** nos **5 seams públicos pré-acordados** abaixo (nenhum teste contra métodos privados ou detalhes internos):
  1. `enxuto.chunking.load_and_chunk_kb` (`tests/test_chunking.py`)
  2. `enxuto.retrieval.Retriever.search` (`tests/test_retrieval.py`) — inclui validação empírica dos scores *on-topic* vs *off-topic* que calibram `LOCAL_TFIDF_THRESHOLD`
  3. `enxuto.agent.Agent.reply` (`tests/test_agent.py`) — valida saída estruturada `{resposta, encontrou, fontes_usadas}`, `verboso` (~3–4 msgs) vs `enxuto` (1 msg) e 0 chamadas ao provider quando o portão RAG bloqueia
  4. `enxuto.pricing.calculate_cost` (`tests/test_pricing.py`) — valida tarifa `0.0068` / `0.0625`, conversão BRL e economia percentual
  5. `GET /compare` e `POST /compare` (`tests/test_compare.py`) — valida resposta lado a lado offline via `FastAPI TestClient`
- **Volume alvo:** ~10 a 15 testes curtos e expressivos no total (2–3 por seam).
- **Providers ao vivo (Etapa 5):** testados sem rede via `httpx.MockTransport` para validar o contrato HTTP e leitura de env vars sem consumir cota nem expor chaves.

---

## 7. Boundaries & Versionamento Git/GitHub

### Always do
- **Regra de explicação (Seção 7.1 do briefing):** antes de criar cada arquivo, explicar em 2–3 linhas o que ele faz e o porquê da decisão; depois do código, fornecer o comando exato ou pergunta de exemplo para testar a etapa.
- **Uma etapa por vez (Seção 7.5):** só avançar para a etapa seguinte após a etapa atual passar nos testes.
- **Commit ao fim de cada etapa:** manter histórico limpo no Git (branch `main`) com mensagens claras e descritivas do que foi entregue naquela etapa.
- **Rodar `pytest`** antes de concluir qualquer etapa de código.
- **Dados 100% fictícios:** toda a base `kb/` pertence exclusivamente à **Loja Aurora**.

### Ask first
- Qualquer mudança de arquitetura, adição de dependência fora do `requirements.txt` enxuto ou alteração de escopo.
- Criação do repositório remoto no GitHub e primeiro `git push` (utilizando o **PAT — Personal Access Token** fornecido pelo usuário exclusivamente em tempo de execução via variável de ambiente/header temporário, nunca salvo em disco nem na URL do remote).

### Never do
- **NUNCA** commitar arquivo `.env`, chaves de API (`GROQ_API_KEY`, `OPENROUTER_API_KEY`, `GEMINI_API_KEY`) ou o **PAT do GitHub** no código, no histórico Git ou em `.git/config`.
- **NUNCA** citar ou copiar políticas/dados de empresas ou marcas reais na base `kb/`.
- **NUNCA** expandir o escopo com banco de dados, autenticação, deploy, frontend elaborado ou suíte inflada de testes.
- **NUNCA** remover ou enfraquecer um teste falhando sem aprovação explícita.

---

## 8. Success Criteria (Critério de Pronto)

- [ ] Repositório Git inicializado desde a Fase 1, com `.gitignore` protegendo `.env` e `.venv`, commits limpos por etapa e pronto para sincronização no GitHub via PAT sem expor segredos.
- [ ] Aplicação sobe localmente com 1 comando (`uvicorn enxuto.app:app --reload`) em modo `offline` (sem internet e sem chave de API) e abre `/compare`.
- [ ] Pergunta válida da base `kb/` mostra o modo `verboso` usando ~4 mensagens (~US$ 0,0272) contra 1 mensagem do modo `enxuto` (US$ 0,0068), com economia de ~75%, valores em USD/BRL, tokens estimados e apenas as fontes realmente usadas (`fontes_usadas`).
- [ ] Pergunta fora de escopo é bloqueada pelo **Portão RAG** (`encontrou=False`, `fontes_usadas=[]`), devolve resposta fixa de "não encontrei" e registra **0 tokens de geração** sem invocar o LLM.
- [ ] Todos os testes dos 5 seams públicos passam com `.\.venv\Scripts\python.exe -m pytest -v`.
- [ ] Calibração empírica de `LOCAL_TFIDF_THRESHOLD` (scores *on-topic* vs *off-topic*) está registrada e explicável ao lado de `PROD_EMBEDDING_THRESHOLD = 0.70`.
- [ ] Cada arquivo do repositório pode ser explicado pelo Lucas em 1 frase durante a entrevista.

---

## 9. Out of Scope (Deferred — V2 Backlog)

- Banco de dados e `pgvector` com embeddings densos reais (ex.: Vertex AI / Gemini Embeddings) — *adiado para manter a demo 100% offline e sem infraestrutura*.
- Autenticação, multi-tenancy e deploy em nuvem — *desnecessário para protótipo local de entrevista*.
- Integração real com WhatsApp Cloud API ou plataforma Blip — *substituída pela simulação fiel de mensagens e tabela oficial de tarifas Meta*.
- Frontend SPA (React/Next.js) — *substituído por página HTML/CSS enxuta servida pelo próprio FastAPI em `/compare`*.
- Métricas de produção (taxa de resolução em 1 mensagem, reabertura de conversa, custo por conversa resolvida) — *apresentadas no roteiro de demo como próximo passo*.

---

## 10. Open Questions

1. **Revisão da `SPEC.md`:** A especificação acima reflete exatamente tudo o que você quer construir, ou deseja ajustar algum detalhe (por exemplo, o câmbio padrão `USD_TO_BRL = 5.80` ou a lista de tópicos da Loja Aurora)?
2. **Repositório no GitHub:** Quando quiser criar o remoto e fazer o primeiro `push`, qual nome de repositório deseja no seu GitHub (`lcs-rg/enxuto`?) e prefere repositório **público** ou **privado**? *(Não precisa enviar o PAT agora — só quando formos criar/sincronizar o remoto, e sempre fora de qualquer arquivo versionado.)*
