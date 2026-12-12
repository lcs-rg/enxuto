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
- **Tela de comparação:** endpoint `/compare` com página simples lado a lado,
  verboso vs enxuto, para a mesma pergunta.

## 5. Fora de escopo (não construir)

Banco de dados, autenticação, deploy, frontend elaborado, suíte extensa de
testes, integração real com WhatsApp ou com a Blip, dados de empresas reais.
É um protótipo de entrevista, não um produto.

## 6. Ordem de construção

1. Base de conhecimento (`kb/`) + chunking.
2. Retrieval híbrido + portão RAG.
3. Os dois modos do agente (`verboso` e `enxuto`) + provider offline.
4. Medidor de custo (`pricing.py`) + tela `/compare`.
5. Providers ao vivo (Groq primeiro) atrás da mesma abstração.
6. README com a história do projeto + roteiro de demo de 2 minutos.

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
   aqui é tratar a mensagem como unidade de custo, não só o token."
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
