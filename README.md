# Enxuto

Protótipo de estudo sobre **eficiência de custo por mensagem** em agentes de atendimento no WhatsApp: desde 01/10/2026, cada resposta de serviço no Brasil custa US$ 0,0068 após a cota gratuita, então um agente verboso que quebra a resposta em 4 mensagens multiplica o custo do cliente antes mesmo dos tokens de LLM.

O **Enxuto** compara lado a lado, sobre a mesma base fictícia (**Loja Aurora**), um modo **verboso** (~4 mensagens) contra um modo **enxuto** (1 mensagem direta + fonte + próxima ação), usando RAG híbrido em Python puro (BM25 + TF-IDF + RRF), Portão RAG (custo zero de geração para perguntas fora de escopo), saída estruturada, LangGraph e medidor de custo Meta — funcionando 100% offline.

- **Especificação completa (fonte de verdade):** [`SPEC.md`](SPEC.md)
- **Plano técnico e etapas:** [`tasks/plan.md`](tasks/plan.md) e [`tasks/todo.md`](tasks/todo.md)

> *Projeto independente de estudo, sem afiliação com a Blip ou com a Meta. Todos os dados da Loja Aurora são fictícios.*
