# Gerar a quest de um nível

A base visual é fixa. Esta execução só lê projetos e regrava o pacote local da pasta de nível recebida.

Não edite `quest/index.html`, `quest/styles.css`, `quest/game.js`, `quest/schema.json`, `quest/check_pack.py`, este arquivo, nem o `index.html` de nenhum nível.

## Entrada

A pasta de nível é uma destas:

- `quest/junior`
- `quest/mid-level`
- `quest/senior`
- `quest/staff`

Leia o `source.json` dessa pasta. O campo `projects` é o único conjunto de código permitido. Exemplo: `quest/junior/source.json` aponta para `projects/junior`.

## Leitura

1. Liste os diretórios de projeto que existem de verdade dentro de `projects`. Ignore um nome que apareça só num README se a pasta não existir.
2. Leia o README de cada projeto presente. Abra código, testes ou configuração só quando o README não bastar para entender a decisão e o motivo dela.
3. Se a pasta de projetos só tiver `.gitkeep`, pare. Não invente perguntas e não crie `local/pack.json`.

## Saída

Grave somente `quest/<nível>/local/pack.json`. Crie a pasta `local/` se ela não existir. Esse caminho está no `.gitignore`. Não faça `git add -f` nele.

Se já existir um pacote, leia os enunciados. Uma campanha nova reformula e troca os distratores. Se os enunciados atuais forem detalhe de implementação, ou se não passarem na checagem de qualidade abaixo, substitua o conjunto: não preserve pergunta ruim só para não repetir a frase. Embaralhe a ordem dentro de cada banco.

O pacote novo tem um `campaignId` novo, em UTC (`YYYY-MM-DDTHH:MM:SSZ`). O jogo separa o `localStorage` por nível e por esse id, então a campanha começa zerada.

## Nome

A quest não tem um produto global. O nome da tela é Quest. O campo `project` só guarda de qual projeto a ideia saiu. O enunciado, as alternativas e a explicação não citam pasta, módulo, arquivo, menu nem o nome de um sistema.

## Forma

O JSON obedece a `quest/schema.json`.

- `level` é o nome da pasta (`junior`, `mid-level`, `senior` ou `staff`).
- `projects` é o valor do `source.json`.
- Três bancos: `concept`, `technology` e `usecase`.
- Cada pergunta tem quatro `choices`. `answer` é o índice `0`–`3` da alternativa certa, depois de embaralhar as alternativas.
- `project` é o nome da pasta do projeto, não o título do README.
- Interface e enunciados em português.
- Um fato que os arquivos não mostram não vira pergunta.

## Método: primeiro o conceito, depois a pergunta

Não escreva perguntas direto do README. Faça em duas etapas.

**Etapa 1. Extraia conceitos transferíveis.** Para cada projeto, liste de 3 a 6 ideias que uma pessoa leva para qualquer outro sistema. Cada ideia vira uma ficha de uma linha: *nome do conceito, o que ele garante, o erro típico de quem não o conhece*. Exemplos de ficha: "validar na borda: dado ruim não chega ao domínio; erro típico: validar só na tela". "Segredo fora do código: a chave vive no ambiente; erro típico: commitar a chave 'só para testar'".

Uma decisão que só vale dentro de um projeto não é ficha. "O pedido nasce pendente" é regra de um sistema, não conceito. Descarte. "Todo recurso novo nasce num estado inicial definido e explícito" é conceito.

**Etapa 2. Escreva uma pergunta por ficha**, só das fichas que passarem na checagem de qualidade. A quantidade é a de conceitos bons, não um número redondo. Dez perguntas boas valem mais que quarenta e oito fracas. Não force a mesma quantidade por projeto. Cubra os projetos, mas deixe quem rendeu menos conceito render menos.

## O que torna uma pergunta boa

**Autossuficiente.** Quem nunca abriu os projetos responde só com o que está escrito e com o que se espera do nível. Nunca use "o pedido", "a etapa", "a regra" ou "a tela" como se o leitor já conhecesse o sistema. Apresente o cenário em duas ou três frases, com um contexto concreto e comum: uma biblioteca, uma loja, um app de entregas, um time de suporte. O cenário pode ser outro domínio que não o do projeto. O que vem do projeto é o conceito, não a história.

**Calibrada para o nível.** Junior mede fixação: reconhecer o conceito, aplicá-lo num caso simples, ver por que o erro comum dá errado. Não cobra trade-off de arquitetura nem escala. Mid-level cobra escolher entre duas abordagens válidas. Senior e staff cobram custo, risco e consequência de longo prazo. Use o verbo do nível na pergunta.

**Com uma tarefa clara.** O enunciado termina em algo que se decide: o que fazer, o que está errado, o que acontece em seguida, por que falhou. Varie a forma entre as perguntas:

- *Diagnóstico:* "O time viu X. Qual a causa mais provável?"
- *Escolha:* "Precisam de Y. Qual abordagem atende?"
- *Previsão:* "Se o código faz X, o que a pessoa vê?"
- *Violação:* "Qual destas condutas quebra a boa prática de Z?"
- *Porquê:* "Por que separar A de B ajuda aqui?"

No máximo duas perguntas em cada dez podem abrir com "Qual princípio". Não use "Qual princípio" como muleta para esconder que a tarefa não foi pensada.

**Distratores que ensinam.** Cada errada é um erro que uma pessoa real comete, escrito como ela justificaria. Pergunte-se: "quem erraria isso, e por quê?". Se ninguém sério escolheria a alternativa, troque. Proibido: negação absurda ("apagar tudo"), alternativa que contradiz o enunciado, alternativa só diferente em uma palavra. As quatro têm o mesmo tamanho, a mesma estrutura e o mesmo tom. A certa não é a mais longa nem a mais detalhada, e não traz justificativa embutida: o "porque" fica na explicação.

**Tamanho das alternativas (regra numérica).** Em cada pergunta, a maior alternativa tem no máximo 25% mais caracteres que a menor, e a diferença entre a de mais e a de menos palavras é de no máximo 3. Uma certa curta e seca ("Cada camada tem uma responsabilidade") pede erradas igualmente curtas, e uma certa longa pede erradas que também detalham. Quando a certa precisar de mais palavras, enxugue a certa ou alongue as erradas com um detalhe plausível, nunca com enchimento. Nas perguntas em que a certa acaba mais longa, a errada mais tentadora também deve empatar ou passar dela. No pacote inteiro, a certa só pode ser a única mais longa em até 35% das perguntas, e a única mais curta também em até 35% (o acaso dá 25% para cada). Não corrija um vício criando o contrário: uma certa sempre curta entrega a resposta tanto quanto uma sempre longa.

**Explicação que fecha o conceito.** Três partes curtas: o conceito em uma frase; por que a certa resolve o cenário; o erro que cada distrator representa, com uma frase para o mais tentador. Quem errou precisa sair entendendo, não só vendo a resposta.

**Um conceito, uma resposta defensável.** Se uma pessoa experiente puder defender duas alternativas, reescreva. Se a certa depende de uma convenção do projeto que o enunciado não diz, descarte.

## Os três bancos

- `concept`: o que é a ideia e por que existe. Perguntas de reconhecer, diferenciar e explicar. "Qual a diferença entre X e Y?", "Por que separar A de B?".
- `technology`: qual tipo de mecanismo resolve o problema (camada, validação, arquivo de configuração, teste automatizado, variável de ambiente, fila, cache). Fale do mecanismo e não do nome de uma ferramenta, a menos que o nível exija a ferramenta e os projetos a usem de fato.
- `usecase`: o que a pessoa ou o sistema faz diante da situação. O foco é o comportamento esperado, o passo seguinte ou o sintoma do erro.

## Proibido

- Citar projeto, pasta, módulo, arquivo, função, argumento, tecla, opção de menu, versão ou nome de produto.
- Perguntar o que um atalho imprime, o número de uma opção ou qualquer detalhe que só se sabe lendo o código.
- Pergunta cuja resposta é uma regra de negócio inventada de um dos projetos.
- Cenário de uma linha sem contexto, com termos que só o repositório define.
- Resposta certa começando com "Nada mudou." ou outra frase seca que é uma fórmula do projeto. Reescreva em linguagem de quem ensina.

## Checagem antes de gravar

Releia o pacote e, para cada pergunta, responda sim ou não. Uma resposta "não" corrige ou descarta a pergunta.

1. Quem nunca viu os projetos entende o cenário e responde só com o que está escrito?
2. O conceito serve em qualquer outro sistema?
3. As três erradas são erros plausíveis, e não absurdos?
4. As quatro alternativas têm tamanho e estrutura parecidos, dentro do limite numérico? A certa não se destaca por ser a mais longa?
5. Há uma só resposta defensável?
6. A pergunta é adequada ao nível, nem tão trivial nem tão profunda?
7. A explicação diz por que a certa vale e por que o distrator mais tentador falha?

Depois, confira o conjunto:

- Nenhum enunciado repete a forma do vizinho. No máximo duas em dez abrem com "Qual princípio".
- A resposta certa não cai quase sempre na mesma posição. Confira a distribuição de `answer`.
- Nenhum conceito aparece em duas perguntas só reescritas.
- O JSON valida contra `quest/schema.json`.
- Rode `python3 quest/check_pack.py quest/<nível>/local/pack.json`. Ele reprova alternativas fora do limite de tamanho, certa quase sempre mais longa ou mais curta e resposta concentrada numa posição. Se reprovar, reescreva as perguntas apontadas e rode de novo até dar `OK`. Só então termine.
