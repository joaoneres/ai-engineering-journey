# Quest

Quiz conceitual sobre as decisões técnicas dos projetos de cada nível: por que cada peça foi desenhada assim, o que custa e quando deixaria de valer. A tela é fixa. As perguntas ficam num pacote local, por nível, e não entram no Git.

A quest se chama Quest. Ela cobre o que estiver na pasta de projetos do nível. O nome de um sistema, como FilaFácil, só entra na pergunta quando aquele projeto usa esse nome. Um projeto com outro nome entra com o nome dele.

## 1. Como abrir

Na raiz do repositório:

```bash
python3 -m http.server
```

Abra `http://127.0.0.1:8000/quest/`.

Escolha o nível. O junior já tem pacote, em `quest/junior/local/pack.json`. Mid-level, senior e staff abrem a tela e avisam que ainda não há pacote.

O navegador precisa desse servidor. Abrir o `index.html` direto no disco bloqueia a leitura do pacote.

## 2. Como jogar

Cada nível tem três quests: Conceitos (por que a decisão foi tomada), Tecnologias (como o mecanismo resolve) e Casos de uso (e se o cenário mudar). Cada pergunta nasce de uma decisão técnica real dos projetos. O enunciado descreve o cenário sem citar arquivo, classe ou função. A quantidade é a das decisões que aquele nível sustenta. Uma sessão traz 10 perguntas ainda não acertadas. Acerto vale 10 XP e sobe a sequência. Erro zera a sequência e mostra a explicação. O progresso fica no navegador. "Zerar esta campanha" apaga só esse nível.

## 3. Como gerar de novo

Aponte um agente para [AGENT.md](AGENT.md) e para a pasta do nível, por exemplo `quest/junior`. Ele lê o `source.json` dessa pasta e o código dos projetos ligados, grava primeiro o dossiê de decisões em `quest/<nível>/local/decisions.md` e depois as perguntas em `quest/<nível>/local/pack.json`. Cada pergunta aponta para uma ficha do dossiê, então dá para auditar de onde ela saiu. `python3 quest/check_pack.py quest/<nível>/local/pack.json` confere a forma.

| Nível | Projetos | Pacote |
| --- | --- | --- |
| `quest/junior` | `projects/junior` | `quest/junior/local/pack.json` |
| `quest/mid-level` | `projects/mid-level` | `quest/mid-level/local/pack.json` |
| `quest/senior` | `projects/senior` | `quest/senior/local/pack.json` |
| `quest/staff` | `projects/staff` | `quest/staff/local/pack.json` |

`quest/*/local/` está no `.gitignore`. Não force o add desse arquivo. Um pacote novo troca o `campaignId` e a campanha daquele nível começa zerada.
