# Gerar a quest de um nível

A quest é um quiz conceitual sobre **as decisões técnicas** dos projetos de um nível: por que cada peça foi desenhada assim, o que ela custa, o que ela evita e quando deixaria de valer. Ela não mede memória do código nem princípios genéricos.

A base visual é fixa. Esta execução só lê projetos e regrava os arquivos locais da pasta de nível recebida.

Não edite `quest/index.html`, `quest/styles.css`, `quest/game.js`, `quest/schema.json`, `quest/check_pack.py`, este arquivo, nem o `index.html` de nenhum nível.

## Entrada

A pasta de nível é uma destas: `quest/junior`, `quest/mid-level`, `quest/senior`, `quest/staff`.

Leia o `source.json` dessa pasta. O campo `projects` é o único conjunto de código permitido. Liste os diretórios de projeto que existem de verdade. Se só houver `.gitkeep`, pare: não invente perguntas e não crie nada.

## Saída

Dois arquivos, nesta ordem, em `quest/<nível>/local/` (que está no `.gitignore`; não faça `git add -f`):

1. `decisions.md`: o dossiê de decisões (etapa 1).
2. `pack.json`: as perguntas (etapa 2), que obedecem a `quest/schema.json`.

Um pacote novo tem um `campaignId` novo, em UTC (`YYYY-MM-DDTHH:MM:SSZ`), e a campanha começa zerada. Se já existir um pacote, não o use como base: regenere a partir do dossiê.

## Etapa 1: dossiê de decisões

**Leia o código, não só o README.** Leia o README, depois a raiz de composição (onde as classes concretas são montadas), as fronteiras (contratos, interfaces, DTOs), o domínio e os testes. Os testes mostram o que o autor quis garantir. O README diz *o que* foi feito; o *porquê* quase sempre está no formato do código.

Uma decisão técnica é uma escolha em que uma pessoa competente poderia ter feito outra coisa. Exemplos: passar a persistência por um contrato em vez de importar o banco; publicar eventos no serviço depois da gravação em vez de chamar os canais de dentro da entidade; testar com um repositório falso em memória e só um teste com arquivo real; validar a entrada num DTO na borda; não ter setter público de status.

Não é decisão: um nome, uma constante, uma regra de negócio ("São Paulo vale 3"), a lista de menus, algo que não tinha alternativa razoável.

Para cada decisão, escreva uma ficha em `decisions.md` com este formato:

```markdown
## D03 — Eventos publicados pelo serviço depois da gravação

- **Projeto:** pickup-hub
- **Evidência:** services/pickup_service.py (publica depois do insert); domain/pickup.py (só registra o evento)
- **Escolha:** a entidade registra o fato; o serviço publica aos observadores depois que o repositório confirma.
- **Força:** o aviso não pode sair para algo que não foi gravado; a entidade não deve conhecer canais.
- **Alternativa rejeitada:** a entidade chama os observadores no momento em que muda.
- **Custo aceito:** o serviço precisa lembrar de puxar e publicar os eventos em cada caso de uso.
- **Quando deixaria de valer:** se o aviso precisasse ser garantido mesmo com queda entre gravar e publicar (aí entra outbox ou fila).
- **Confusão comum:** achar que o Observer serve para deixar o aviso assíncrono ou mais rápido.
```

Regras do dossiê:

- Cada campo é preenchido a partir do código. A alternativa rejeitada e o "quando deixaria de valer" podem ser inferidos, mas precisam ser o que uma pessoa experiente diria, não invenção.
- Se você não consegue escrever a força e a alternativa rejeitada, a ficha não é uma decisão. Descarte.
- Quantidade: o que o projeto sustenta. Um projeto pequeno rende 3 ou 4 decisões; um projeto com padrões explícitos rende de 8 a 12.
- Numere `D01`, `D02`… sem repetir entre projetos do mesmo nível.

## Etapa 2: perguntas a partir do dossiê

Cada pergunta nasce de uma ficha e guarda o id dela no campo `decision`. Uma ficha rende de 1 a 3 perguntas, cada uma num banco ou formato diferente. Não é preciso tirar pergunta de toda ficha.

### Os três bancos

- `concept`: **Por quê.** A força por trás da decisão e o trade-off. O que ela compra, o que custa, o que daria errado sem ela.
- `technology`: **Como.** O mecanismo, padrão ou ferramenta e como ele resolve a força. Inclui separar mecanismos vizinhos que costumam ser confundidos: Strategy × Factory, Observer × chamada direta, DTO × objeto de valor × entidade, contrato × implementação, repositório falso × mock × arquivo temporário.
- `usecase`: **E se.** A decisão diante de uma mudança ou de uma falha: chega um requisito novo, alguém remove a peça, aparece um bug, o volume cresce. O que muda, onde dói, o que quebra.

### Formatos

Use pelo menos cinco destes formatos no pacote e não repita o mesmo formato em duas perguntas seguidas:

1. **Porquê contra a alternativa.** "O time escolheu A em vez de B. Que problema concreto de B isso evita?"
2. **Contrafactual.** "Se removessem A e fizessem B, o que passaria a acontecer?"
3. **Pedido de mudança.** "Chega o requisito X. Graças à decisão A, o que precisa mudar, e o que fica intacto?"
4. **Limite.** "Em qual cenário a decisão A deixaria de ser a escolha certa?"
5. **Raciocínio falho.** "Uma colega defende A dizendo que Y. O que está errado nesse argumento?"
6. **Diagnóstico.** "Apareceu o sintoma S. Qual decisão foi violada?"
7. **Mecanismo vizinho.** "Para a força F, por que A serve e o mecanismo parecido C não?"

### Cenário

- Use o domínio do próprio projeto (coletas, entregas, relatórios) e descreva-o em duas a quatro frases, para quem nunca abriu o repositório entender. Não troque o domínio por "uma biblioteca": a decisão perde o contexto que a justifica.
- **Pode e deve** nomear padrões, camadas e tecnologias que o projeto usa de fato: Strategy, Factory, Observer, repositório, DTO, raiz de composição, SQLite, teste unitário com repositório falso, variável de ambiente, pipeline de CI.
- **Não** cite nome de arquivo, pasta, classe, função, argumento, opção de menu ou versão. Diga "a entidade coleta", não `Pickup`; "o método que reconstrói a coleta a partir do banco", não `reconstitute`.
- O enunciado termina numa pergunta que se decide. Nada de "Qual princípio…" (no máximo uma em dez).

### Alternativas

A pergunta só vale se as três erradas forem **tentadoras para alguém que conhece o assunto pela metade**. Monte cada errada a partir de uma destas fontes, de preferência três fontes diferentes:

- **A alternativa rejeitada** da ficha, defendida com o melhor argumento dela.
- **A confusão comum** da ficha (por exemplo, "o Observer deixa o envio assíncrono").
- **Um benefício real, mas de outra decisão** (o motivo certo da Factory oferecido como motivo da Strategy).
- **Uma afirmação verdadeira que não responde à pergunta** (correta em geral, mas não é o que a decisão resolve aqui).
- **Exagero ou extrapolação** da decisão (achar que o contrato também resolve transação, ou que o DTO valida regra de negócio).

Proibido: alternativa absurda que ninguém escolheria ("apagar o banco", "só de madrugada"), alternativa que contradiz o enunciado, duas alternativas que dizem a mesma coisa, certa reconhecível por ter "porque" embutido ou por ser a única específica. A certa e as erradas têm o mesmo nível de detalhe e o mesmo tom.

Teste de cada errada: *"Qual pessoa escolheria esta, e qual é o argumento dela?"* Se você não sabe responder, troque a alternativa.

Tamanho: as quatro alternativas têm tamanho parecido (o checker aceita até 50% de diferença em caracteres e 6 palavras), e a certa não é sistematicamente a mais longa nem a mais curta. Iguale o tamanho dando substância às erradas, nunca com enchimento.

### Explicação

Entre 3 e 6 frases:

1. A decisão e a força que ela atende, em uma frase.
2. Por que a certa responde a este cenário.
3. Por que a errada mais tentadora falha, com o argumento dela levado a sério.
4. Em uma frase, o erro que as outras duas representam.

Quem errou precisa sair sabendo algo que não sabia.

### Calibragem por nível

- **junior:** reconhecer a decisão e o problema que ela evita. Formatos 1, 2 e 6. Um trade-off por pergunta, explícito no enunciado.
- **mid-level:** escolher entre duas abordagens válidas e prever o efeito de uma mudança. Formatos 1, 3, 5 e 7. As erradas incluem a alternativa rejeitada bem defendida.
- **senior:** custo de longo prazo, risco operacional, quando a decisão quebra. Formatos 3, 4 e 5. Pelo menos uma errada é uma escolha que seria certa em outro contexto.
- **staff:** decisões entre sistemas e times, reversibilidade, custo de migrar. Formato 4 predomina.

## Exemplo

Não copie o exemplo para o pacote. Ele só mostra o padrão.

**Ruim** (gerado pela versão anterior deste guia):

> Um sistema avisa o cliente quando uma reserva é criada. Na segunda leitura da mesma reserva, o aviso sai de novo. O fato já tinha sido entregue e a lista interna foi esvaziada na primeira vez. Por que o segundo aviso não deveria existir?
> — Porque o aviso só pode sair de madrugada, nunca numa leitura comum do dia

Ela troca o domínio sem motivo, cobra um detalhe interno ("a lista foi esvaziada"), o enunciado já entrega a resposta e o distrator é absurdo. Também não menciona a decisão real: reconstruir do banco sem emitir evento.

**Bom:**

> Num sistema de coletas, criar uma coleta dispara avisos por e-mail e SMS. Na primeira versão, a própria entidade chamava os canais de aviso no momento em que era criada. O time mudou: a entidade agora só registra o evento "coleta criada", e o serviço publica esse evento aos observadores depois que o repositório confirma a gravação. Que problema concreto essa mudança resolve?
>
> - ✔ O cliente não recebe aviso de uma coleta cuja gravação no banco falhou
> - Os avisos passam a sair em paralelo, e a criação da coleta responde mais rápido
> - O repositório passa a escolher os canais de aviso conforme o tipo de coleta
> - A entidade passa a validar e-mail e telefone antes de aceitar a nova coleta
>
> Explicação: o evento é publicado depois da gravação para que um aviso nunca descreva algo que não existe. Com a chamada dentro da entidade, o aviso saía antes de o banco aceitar, e uma falha na gravação deixava o cliente avisado de uma coleta fantasma. O distrator mais tentador confunde Observer com assincronia: o padrão desacopla quem emite de quem reage, mas aqui a publicação continua síncrona. As outras duas põem no repositório ou na entidade uma responsabilidade que não é deles.

## Checagem antes de terminar

Para cada pergunta, responda sim ou não. Um "não" corrige ou descarta a pergunta.

1. Ela aponta para uma decisão do dossiê, e a resposta depende de entender o *porquê* dessa decisão, não de lembrar o código?
2. Quem nunca abriu o repositório entende o cenário?
3. Cada errada tem uma pessoa e um argumento por trás?
4. Uma pessoa experiente defenderia só uma alternativa?
5. A explicação leva a sério o distrator mais tentador?
6. O nível está certo?

Depois, rode:

```bash
python3 quest/check_pack.py quest/<nível>/local/pack.json
```

Ele valida a forma, confere que cada `decision` existe em `decisions.md`, mede o tamanho das alternativas, a posição das respostas, a repetição de aberturas e a explicação curta demais. Se reprovar, reescreva as perguntas apontadas e rode de novo até dar `OK`. O checker não mede qualidade: passar nele é o mínimo, não a meta.
