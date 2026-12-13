# Enxuto — Spec do projeto

> Salve este arquivo na raiz do projeto (sugestão: `SPEC.md`) e referencie ele
> no Antigravity antes de pedir qualquer código. Ele é a fonte de verdade do
> escopo: se algo aqui conflitar com uma sugestão do modelo, este arquivo vence,
> e qualquer mudança de plano passa por mim antes.

## 1. Contexto

Sou o Lucas, estudante de Engenharia de Software na FIAP e estagiário de
Engenharia de Software e IA na MC1, onde construí um chatbot de atendimento
com RAG híbrido (busca semântica + BM25, fusão por RRF, Gemini via Vertex AI,
portão RAG, saída estruturada).

Estou na fase final de entrevistas do Programa de Estágio Tech.AI da Blip
(empresa brasileira de IA conversacional, forte em WhatsApp), com entrevistas
entre 10 e 18/12/2026. Este MVP é um protótipo que vou apresentar na
entrevista para mostrar que estudei o produto e uma dor real do cliente deles.

Vou precisar explicar e defender cada decisão de código. **Clareza vale mais
que sofisticação.** Se eu não conseguir explicar, não entra.

## 2. A dor que o MVP ataca

- Desde 01/07/2025 a Meta cobra **por mensagem entregue** no WhatsApp, não
  mais por conversa de 24h.
- Desde 01/10/2026, as respostas de atendimento (**service messages**) também
  são cobradas à tarifa de utility, depois das **1.000 gratuitas por
  número/mês**.
- Tarifas Meta no Brasil (lista de 01/10/2026, USD por mensagem entregue):
  marketing **US$ 0,0625**; utility / authentication / service **US$ 0,0068**.
  Fontes: 360dialog.com e bigin.com (comparativos de pricing da WhatsApp
  Business Platform, verificados em 11/12/2026).
- Conclusão: cada mensagem extra de um agente verboso é custo direto para o
  cliente da Blip. Um agente que resolve em 1 mensagem em vez de 4 corta
  cerca de 75% desse custo, antes mesmo de contar tokens de LLM.
- Premissa da demo: o número já passou das 1.000 mensagens de serviço
  gratuitas do mês, então toda resposta é cobrada.
- Munição de entrevista (dossiê de pesquisa, 12/12/2026): a própria Blip
  estimou impacto de até 200% nos custos de algumas empresas com a mudança
  tarifária; a Meta lançou o Meta Business Agent, assistente próprio cobrado
  por token, pressionando plataformas terceiras; na Espanha, mercado de
  expansão europeia da Blip, a mensagem de serviço custa US$ 0,0200, quase o
  triplo do Brasil. No índice Qualidade das Conversas da Blip, Relevância
  (peso 4) e Resolução (peso 3) somam 70% da nota e Fluência pesa só 10%:
  a própria métrica deles premia resolver, não ser verboso. O Enxuto é,
  na prática, o valor Blip.Efficient/Simple ("ir direto ao ponto, eliminar
  excessos") aplicado ao agente.

**A ideia em uma frase:** tratar a *mensagem* como unidade de custo, não só o
token, e projetar o agente para resolver com o menor número de mensagens sem
perder a resposta.

## 3. O que vamos construir

Um agente estilo WhatsApp de uma loja fictícia de e-commerce (**Loja Aurora**,
moda e acessórios; todos os dados inventados, nenhuma marca real), em dois
modos sobre a mesma base de conhecimento:

| Modo | Comportamento |
|---|---|
| `verboso` | Responde com contexto, confirmações e perguntas de follow-up, quebrando a resposta em várias mensagens, como um agente sem controle de mensagens |
| `enxuto` | Responde em **1 mensagem**: resposta direta + fonte + próxima ação; só pergunta de volta se a informação for indispensável |

Uma tela de comparação mostra, para a mesma pergunta: mensagens enviadas,
custo Meta estimado (USD e BRL, câmbio configurável), tokens estimados do LLM
e economia percentual do modo enxuto.

## 4. Arquitetura (decidida; não mudar sem me perguntar)

- **Stack:** Python + FastAPI, projeto pequeno e legível.
- **Base de conhecimento:** arquivos markdown em `kb/`, 15 a 20 tópicos curtos
  da Loja Aurora: troca e devolução, troca de tamanho, prazos de entrega,
  rastreio, pagamento e Pix, cupom de desconto, recuperação de carrinho,
  horário de atendimento, etc.
- **Chunking:** por parágrafo, máximo de 600 caracteres, overlap de 1 unidade.
- **Retrieval híbrido:** BM25 (k1=1,2, b=0,75) + TF-IDF como stand-in local
  dos embeddings, fusão por RRF (k=60), `TOP_K=3`, piso semântico de 0,70.
  São os mesmos parâmetros calibrados no meu chatbot da MC1 (on-topic
  ~0,77–0,81 vs off-topic ~0,57–0,63). Em produção, o TF-IDF seria trocado
  por embeddings reais + pgvector, igual à MC1; deixar isso anotado no código.
- **Portão RAG:** sem trecho relevante acima do piso, o agente **não chama o
  modelo** e responde a mensagem fixa de "não encontrei". Pergunta fora de
  escopo custa zero token de geração, igual ao meu chatbot em produção.
- **Saída estruturada** do agente: `{resposta, encontrou, fontes_usadas}`.
  As fontes exibidas são só as que o agente marcou como usadas.
- **Provider de LLM abstraído** por variável de ambiente `LLM_PROVIDER`:
  - `offline` (padrão): monta a resposta a partir dos trechos recuperados, sem
    chamar modelo nenhum. A demo precisa funcionar sem rede e sem chave.
  - `groq`, `openrouter`, `gemini`: geração ao vivo que reescreve a resposta
    a partir dos trechos. O portão RAG vale em todos os modos.
  - Chaves só por variável de ambiente, nunca no código nem no repositório.
- **Medidor de custo** em arquivo próprio (`pricing.py`) com as tarifas da
  seção 2, fácil de atualizar quando a Meta mudar a tabela.
- **Orquestração com LangGraph:** o fluxo do agente como grafo de estados
  pequeno e explícito: `retrieval → portão RAG (aresta condicional) →
  geração (verboso/enxuto) → medição de custo`. Estado tipado com pergunta,
  trechos, `encontrou`, fontes, mensagens e custo. Os nós chamam as funções
  puras já testadas (retrieval, pricing); o grafo orquestra, não esconde
  regra de negócio. Sem persistência nem checkpointer no MVP. Entra como
  etapa própria depois do núcleo funcionando, com os testes dos seams
  garantindo que o comportamento não muda.
- **Ferramentas via MCP (camada final, opcional):** servidor MCP local
  (stdio) `loja-tools` com duas ferramentas sobre dados fictícios:
  `consultar_pedido` (status e rastreio) e `verificar_estoque`. Um nó de
  ferramenta no grafo chama o MCP quando a pergunta pede ação, não só
  informação da base. Contraste da demo: o modo verboso narra cada passo em
  mensagens separadas ("vou consultar...", "achei!", "segue o rastreio"); o
  enxuto consulta e responde em 1 mensagem. Se o servidor MCP cair, as
  perguntas de base continuam funcionando. É a primeira camada a cortar se o
  tempo apertar.
- **Mascaramento de PII (camada opcional):** nó determinístico antes de
  qualquer chamada de modelo, mascarando CPF, cartão, e-mail e telefone via
  regex. Espelha a boa prática oficial do Blip Studio de nunca processar dado
  sensível aberto em LLM e conecta com verticais reguladas e EU AI Act.
  Barato de construir e testar; entra junto das camadas opcionais.
- **Tela de comparação:** endpoint `/compare` com página simples lado a lado,
  verboso vs enxuto, para a mesma pergunta. Spec do front na subseção abaixo.

### Front-end da tela de comparação

A tela é uma peça de demonstração para a entrevista, não um produto. Critério
de sucesso: em 60 segundos, quem assiste entende a diferença de custo sem
precisar de explicação.

- **Tecnologia:** React + Vite + TypeScript + Tailwind CSS, em `frontend/`.
  Build local gera arquivos estáticos que o FastAPI serve; em desenvolvimento,
  o Vite roda com proxy para a API. Componentes pequenos e nomeados pelo
  papel: `App`, `ChatColumn`, `MessageBubble`, `MetricsCard`,
  `SavingsBanner`, `QuestionChips`, `ProviderBadge`. TypeScript tipando o
  contrato JSON do `/compare`.
- **Identidade visual inspirada na Blip** (manual de marca oficial de 2026,
  blip.ai): azuis principais Blip Night `#072F73`, Blip Dark `#0C4EC0`, Blip
  Action `#1968F0`, Blip Blue Brand `#0096FA` e Blip Light `#C5D9FB`, sobre
  neutros `#141414` a `#F5F5F5`. Verde secundário (Mountain `#1BA766`,
  Shamrock `#35DE90`) só pontual, para a economia; vermelho só para custo e
  conotação negativa, como manda o manual. Cabeçalho e moldura nos azuis
  escuros, destaques em Blip Action, balões de chat neutros e legíveis com
  acento azul na coluna enxuta. Cantos arredondados, tipografia sans limpa
  (fonte do sistema ou empacotada no build, sem CDN). **Sem logo, sem
  mascote, sem marca da Blip**: inspiração de paleta e padrão, com rodapé
  declarando projeto independente de estudo, sem afiliação.
- **Online opcional, nunca requisito:** com internet, o front e a API ganham
  provider de LLM ao vivo (Groq/OpenRouter/Gemini) e câmbio USD/BRL ao vivo
  de API pública, com cache do último valor. Sem internet, tudo degrada com
  elegância: provider offline, câmbio configurado, demo intacta. Falha de
  rede nunca quebra a apresentação.
- **Layout, de cima para baixo:**
  1. Cabeçalho com o nome Enxuto e uma linha de premissa: tarifas Meta
     vigentes e a premissa de que o número já passou das 1.000 mensagens de
     serviço gratuitas do mês. Premissa visível na tela é credibilidade.
  2. Campo de pergunta + chips clicáveis com 4 ou 5 perguntas de exemplo da
     base (troca de tamanho, rastreio, Pix, cupom, carrinho), para a demo
     nunca depender de digitação ao vivo.
  3. Duas colunas lado a lado, **Verboso** à esquerda e **Enxuto** à direita,
     cada uma com visual de conversa de chat: fundo de conversa, balões de
     mensagem com horário. Visual genérico de chat, sem logo nem marca do
     WhatsApp.
  4. Abaixo de cada coluna, cartão de métricas: número de mensagens, custo
     em USD e BRL e tokens estimados do LLM.
  5. Faixa de economia em destaque: percentual e valor economizados pelo
     modo enxuto naquela pergunta.
- **Estados que a tela precisa mostrar:**
  - Pergunta respondida: os dois modos com balões e métricas, economia
    calculada.
  - Pergunta fora de escopo: os dois modos mostram a mensagem fixa de "não
    encontrei", com o selo de que o portão RAG barrou e o custo de geração
    foi zero. Esse estado também é parte da demo.
  - Fontes usadas visíveis em cada resposta, para mostrar o grounding.
  - Selo discreto do provider ativo (`offline`, `groq`, etc.), lido da
    configuração, para transparência durante a demo.
  - Quando a resposta usou ferramenta via MCP, selo "consultou via MCP" na
    coluna, para o entrevistador ver que houve ação, não só texto.
- **Contrato com o back-end:** `POST /compare` recebe `{pergunta}` e devolve
  JSON com `encontrou`, `fontes_usadas`, e para cada modo (`verboso`,
  `enxuto`): `mensagens` (lista de textos, um por balão), `custo_usd`,
  `custo_brl`, `tokens_estimados`; mais `economia` com `percentual`, `usd` e
  `brl`. O front só renderiza esse JSON, nenhuma regra de negócio no
  JavaScript.
- **Leitura em tela compartilhada:** fonte grande, contraste alto, funciona
  bem na largura de um notebook. Sem animação além do essencial.
- **Fora de escopo do front:** login, histórico de perguntas, tela de
  configurações, responsivo mobile elaborado, uso de logo ou mascote da
  Blip.

## 5. Fora de escopo (não construir)

Banco de dados, autenticação, deploy, frontend elaborado, suíte extensa de
testes, integração real com WhatsApp ou com a Blip, dados de empresas reais.
É um protótipo de entrevista, não um produto.

## 6. Ordem de construção

1. Base de conhecimento (`kb/`) + chunking.
2. Retrieval híbrido + portão RAG.
3. Os dois modos do agente (`verboso` e `enxuto`) + provider offline, em
   fluxo direto e simples.
4. Medidor de custo (`pricing.py`) + tela `/compare` (front React).
5. Orquestração com LangGraph sobre o núcleo já testado, sem mudar
   comportamento.
6. Providers ao vivo (Groq primeiro) atrás da mesma abstração.
7. MCP (servidor local `loja-tools` + nó de ferramenta no grafo) e
   mascaramento de PII. Camadas opcionais, primeiros cortes se o tempo
   apertar.
8. README com a história do projeto + roteiro de demo de 2 minutos.

## 7. Regras de trabalho com o agente de código

1. Antes de cada arquivo, explicar em 2 ou 3 linhas o que ele faz e por que
   essa decisão. Depois do código, dizer como testar a etapa com um comando
   ou uma pergunta de exemplo.
2. Código simples, nomes claros, comentários curtos em português onde a
   decisão não for óbvia. Nada de abstração desnecessária.
3. Se algo do plano parecer errado ou houver caminho mais simples, avisar
   antes de mudar. Não expandir o escopo por conta própria.
4. Nunca inventar dados de empresas reais nem usar marca real na base. Tudo
   fictício e assumido como fictício.
5. Uma etapa por vez: só avançar quando a etapa atual estiver testada.
6. Versionamento no GitHub desde o início: repositório Git inicializado já na
   Fase 1, `.gitignore` cobrindo `.env`, `.venv`, `__pycache__` e `*.pyc`,
   commit ao fim de cada etapa com mensagem clara do que foi entregue. Nunca
   commitar chave de API nem arquivo `.env`.

## 8. Critério de pronto

- Rodo localmente com um comando e abro a tela de comparação.
- Faço uma pergunta da base e vejo o modo verboso gastando ~4 mensagens
  contra 1 do enxuto, com o custo dos dois na tela, tudo offline.
- Pergunta fora de escopo cai no portão RAG e não chama modelo.
- Consigo explicar cada arquivo em uma frase.

## 9. Roteiro de demo de 2 minutos (entrevista)

1. **Dor (20s):** "Desde outubro, cada resposta do agente no WhatsApp custa
   US$ 0,0068 no Brasil depois das 1.000 grátis. Agente verboso é custo."
2. **Demo (60s):** abrir `/compare` com uma pergunta real da base; mostrar
   4 mensagens / US$ 0,0272 no verboso contra 1 mensagem / US$ 0,0068 no
   enxuto, mesma resposta, mesmas fontes.
3. **Arquitetura (30s):** "É o mesmo padrão que construí na MC1: RAG híbrido
   com RRF, piso 0,70 calibrado, portão RAG e saída estruturada. A novidade
   aqui é tratar a mensagem como unidade de custo, não só o token. E isso
   conversa com o índice de Qualidade das Conversas de vocês: relevância e
   resolução valem 70% da nota, fluência só 10%. O Enxuto otimiza exatamente
   o que a métrica premia."
4. **Próximo passo (10s):** medir em produção a taxa de resolução em 1
   mensagem, a reabertura de conversa e o custo por conversa resolvida.

## 10. Decisões registradas

- 12/12/2026: ideia escolhida entre Enxuto, KB Doctor e Handoff Perfeito.
  Enxuto venceu pela história de negócio mais forte e conexão direta com o
  custo por mensagem.
- 12/12/2026: loja fictícia genérica de e-commerce, jornada modelada em
  checkout, troca, rastreio e recuperação de carrinho. Sem marca real.
- 12/12/2026: provider de LLM abstraído; offline como padrão da demo,
  Groq/OpenRouter/Gemini como opções ao vivo.
- 12/12/2026: construção do zero pelo Lucas, com agente de código guiando
  por etapas. Specs e planejamento no Gemini 4 Neon (Antigravity).
- 12/12/2026: BM25 e TF-IDF em Python puro, sem rank-bm25 nem scikit-learn
  (mesma matemática, código explicável). Projeto versionado no GitHub do
  Lucas desde o início, commit por etapa.
- 12/12/2026: spec do front-end da tela de comparação adicionada e revisada
  a pedido do Lucas: React + Vite + TypeScript + Tailwind (build local
  servido pelo FastAPI), identidade visual inspirada na paleta oficial da
  Blip (manual de marca 2026) sem usar logo/mascote, funcionalidades online
  opcionais (provider ao vivo, câmbio ao vivo) com fallback offline; contrato
  JSON do `/compare` definido no briefing.
- 12/12/2026: LangGraph como orquestração do fluxo do agente (grafo pequeno,
  portão RAG como aresta condicional), entrando depois do núcleo testado; MCP
  como camada final opcional (servidor local `loja-tools`, consultar_pedido e
  verificar_estoque), primeiro corte se o tempo apertar.
- 12/12/2026: dossiê de deep research trazido pelo Lucas validou a tese do
  Enxuto de forma independente (dor nº 1 e projeto recomendado nº 1 do dossiê
  são o mesmo problema). Incorporados: munição de pitch (impacto de até 200%
  estimado pela Blip, Meta Business Agent, tarifa da Espanha, pesos do
  índice Qualidade das Conversas, vínculo com Blip.Efficient/Simple) e
  mascaramento de PII como camada opcional.
