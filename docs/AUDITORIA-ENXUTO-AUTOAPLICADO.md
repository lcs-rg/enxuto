# Enxuto aplicando o que demonstra — auditoria de 18/12/2026 à noite

Conferi o Enxuto público (enxuto.onrender.com/compare) hoje à noite, pensando na sua ideia: ele não só mostrar a economia, mas já ter resolvido nele mesmo o que demonstra. Carregou em segundos, sem cold start perceptível nesta visita, provider GROQ, sem fallback visível. O que segue é o que um Arthur olhando com olho técnico pode apertar, em ordem de impacto para segunda.

## O que está sólido

- Comparação automática ao abrir: Verboso 4 mensagens / US$ 0,0272 contra Enxuto 1 mensagem / US$ 0,0068, banner de 75% menos custo Meta, premissas exibidas (tarifa service, cota gratuita excedida, câmbio configurado R$ 5,80).
- Mesma fonte citada nos dois modos (troca-de-tamanho.md) e rodapé honesto: projeto independente, dados fictícios.

## Os 4 pontos que enfraquecem o pitch, e o conserto de cada um

### 1. A economia de 75% é só do custo Meta; token cai só ~12%
Tokens estimados: 1.589 no Verboso, 1.405 no Enxuto. E o custo do LLM não é monetizado. Se o Arthur fizer a conta, "75% menos custo" vira "75% menos custo Meta, custo total bem menos".
Conserto (escolha um, o primeiro é o mais forte):
- Aplicar no próprio Enxuto o que ele prega: cache da resposta da base para pergunta repetida e/ou portão RAG respondendo sem LLM quando a fonte resolve, e mostrar o token do modo Enxuto caindo de verdade. Aí a frase vira "ele pratica: segunda vez que essa pergunta chega, custa quase zero".
- Ou monetizar o LLM nos dois modos e mostrar custo total, mesmo que a economia total fique menor. Honestidade vira o argumento.

### 2. Nenhum dos modos resolve; só encurta
O Verboso pede código do pedido e tamanho; o Enxuto manda ao portal, sem coletar nada nem iniciar a troca. O pitch é "resolver em menos mensagens", mas a demo mostra "responder em menos mensagens".
Conserto: a cena principal terminar com a troca iniciada (código MCP de troca gerado, como já acontece na cena de pedido AUR-1042) em 1 mensagem enxuta contra 4 verbosas. Resolução demonstrada, não só encurtamento.

### 3. Baseline verboso parece montado para perder
Saudação como mensagem separada infla o Verboso; o Enxuto concentra tudo num parágrafo denso. Um entrevistador de PS, que vive de operação real, percebe.
Conserto: verboso realista (2–3 mensagens que um bot mal desenhado de verdade manda) e enxuto legível em blocos curtos dentro da mesma mensagem. A economia pode cair de 75% para 50–66% e ficar mais crível.

### 4. Detalhes que entregam descuido
- Horários das mensagens em UTC (23:19 quando eram 20:19 em SP). Fuso explícito America/Sao_Paulo, igual à lição do bot do salão.
- Câmbio fixo R$ 5,80 rotulado como configurado está ok, mas se der, buscar o câmbio do dia ou deixar a data do câmbio visível.
- Tarifa marketing citada e não usada: ou usa numa segunda cena, ou tira da premissa para não abrir pergunta sem resposta.

## Ordem para o fim de semana (sem quebrar o que funciona)

1. Fuso horário e rótulos honestos (minutos, risco zero).
2. Cena principal resolvendo de verdade via MCP (o conserto que muda a conversa).
3. Cache/portão sem LLM na pergunta repetida, com o número aparecendo na tela.
4. Só se sobrar tempo: baseline verboso realista e custo total monetizado.

Regra de ouro: nada disso pode quebrar a demo que já funciona. Cada item entra com teste, e a versão atual continua sendo o plano B de segunda: abrir minutos antes, por causa do cold start já observado de ~23s em 14/12.

## Prompt curto para o agy (modelo forte só no item 2)

Leia o README e a cena de comparação. Quero o Enxuto aplicando nele mesmo o que demonstra, sem quebrar a demo atual (54 testes verdes são o piso; rode-os antes e depois de cada item):
1. Horários em America/Sao_Paulo explícito, nunca UTC do servidor.
2. Na cena principal de troca de tamanho, o modo Enxuto termina com a troca iniciada e código gerado via MCP, em 1 mensagem; o Verboso chega ao mesmo resultado em mais mensagens. Resolução demonstrada nos dois, diferença só no custo.
3. Pergunta repetida idêntica responde do cache/portão sem chamar o LLM, e a tela mostra tokens ~0 e custo Meta da resposta cacheada com rótulo claro.
4. Mostre custo total estimado (Meta + LLM) além do custo Meta, sem esconder que a economia de 75% é só da parte Meta.
Não mude premissas de tarifa nem o câmbio configurado. Ao terminar cada item, me mostre o diff resumido e o resultado dos testes antes de seguir.

## Como falar disso na entrevista, se não der tempo de consertar tudo

"Hoje ele demonstra a economia de mensagem; o próximo passo, que já está desenhado, é ele praticar o que prega: cache e portão sem LLM para a pergunta repetida, e a cena terminando com a troca iniciada, não só respondida. Sei que os 75% são só do custo Meta; token cai menos, e é exatamente aí que está o trabalho de PS: outcome com custo total na mesa."
