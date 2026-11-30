#!/usr/bin/env python3
"""Confere a forma de um pacote da quest.

Uso: python3 quest/check_pack.py quest/<nível>/local/pack.json

Confere: campos obrigatórios, vínculo de cada pergunta com uma decisão de
decisions.md (na mesma pasta), tamanho das alternativas, posição das respostas,
aberturas repetidas, muleta "Qual princípio" e explicação curta demais.
Não mede qualidade: passar aqui é o mínimo.
Sai com código 1 se algo reprova.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

MAX_CHAR_RATIO = 1.5       # maior alternativa / menor, em caracteres
MAX_WORD_DIFF = 6          # maior - menor, em palavras
MAX_EXTREME_SHARE = 0.35   # fatia em que a certa é a única mais longa (e o mesmo para a única mais curta)
MAX_POSITION_SHARE = 0.40  # fatia de uma mesma posição de resposta
MIN_EXPLANATION = 220      # caracteres
MAX_PRINCIPLE_SHARE = 0.10 # enunciados com "qual princípio"
OPENING_WORDS = 4          # aberturas iguais nessas palavras contam como repetição
MAX_SAME_OPENING = 2
MAX_PER_DECISION = 3
REQUIRED = ["id", "bank", "decision", "project", "prompt", "choices", "answer", "explanation"]
BANKS = {"concept", "technology", "usecase"}


def opening(text):
    return " ".join(re.findall(r"\w+", text.lower())[:OPENING_WORDS])


def main(path):
    path = Path(path)
    pack = json.loads(path.read_text(encoding="utf-8"))
    qs = pack.get("questions", [])
    errors = []

    dossier = path.with_name("decisions.md")
    known = set()
    if dossier.exists():
        known = set(re.findall(r"^##\s+(D\d+)\b", dossier.read_text(encoding="utf-8"), re.M))
    else:
        errors.append(f"[dossiê] {dossier} não existe; a etapa 1 vem antes das perguntas")

    ids = Counter(q.get("id") for q in qs)
    for qid, n in ids.items():
        if n > 1:
            errors.append(f"[id] {qid} aparece {n} vezes")

    longest = shortest = 0
    per_decision = Counter()
    decision_bank = Counter()
    for q in qs:
        qid = q.get("id", "?")
        missing = [k for k in REQUIRED if k not in q]
        if missing:
            errors.append(f"[campos] {qid}: falta {missing}")
            continue
        if q["bank"] not in BANKS:
            errors.append(f"[banco] {qid}: '{q['bank']}' não é {sorted(BANKS)}")
        if known and q["decision"] not in known:
            errors.append(f"[dossiê] {qid}: decisão {q['decision']} não está em decisions.md")
        per_decision[q["decision"]] += 1
        decision_bank[(q["decision"], q["bank"])] += 1

        ch = q["choices"]
        if len(ch) != 4 or len(set(c.strip().lower() for c in ch)) != 4:
            errors.append(f"[alternativas] {qid}: precisa de quatro alternativas distintas")
            continue
        if not isinstance(q["answer"], int) or not 0 <= q["answer"] <= 3:
            errors.append(f"[resposta] {qid}: answer precisa ser 0–3")
            continue
        chars = [len(c) for c in ch]
        words = [len(c.split()) for c in ch]
        if max(chars) / min(chars) > MAX_CHAR_RATIO:
            errors.append(f"[tamanho] {qid}: caracteres {chars} (razão {max(chars)/min(chars):.2f} > {MAX_CHAR_RATIO})")
        if max(words) - min(words) > MAX_WORD_DIFF:
            errors.append(f"[tamanho] {qid}: palavras {words} (diferença > {MAX_WORD_DIFF})")
        if chars[q["answer"]] == max(chars) and chars.count(max(chars)) == 1:
            longest += 1
        if chars[q["answer"]] == min(chars) and chars.count(min(chars)) == 1:
            shortest += 1
        if len(q["explanation"]) < MIN_EXPLANATION:
            errors.append(f"[explicação] {qid}: {len(q['explanation'])} caracteres (mínimo {MIN_EXPLANATION})")

    for d, n in per_decision.items():
        if n > MAX_PER_DECISION:
            errors.append(f"[decisão] {d} rende {n} perguntas (máximo {MAX_PER_DECISION})")
    for (d, b), n in decision_bank.items():
        if n > 1:
            errors.append(f"[decisão] {d} tem {n} perguntas no banco {b}; varie o banco")

    openings = Counter(opening(q.get("prompt", "")) for q in qs)
    for o, n in openings.items():
        if n > MAX_SAME_OPENING:
            errors.append(f"[abertura] {n} enunciados começam com '{o}…'")

    n = len(qs)
    principle = sum("qual princípio" in q.get("prompt", "").lower() for q in qs)
    pos = Counter(q.get("answer") for q in qs)
    share_long = longest / n if n else 0
    share_short = shortest / n if n else 0
    top = max(pos.values()) / n if n else 0
    if n and principle / n > MAX_PRINCIPLE_SHARE:
        errors.append(f"[muleta] {principle} enunciados usam 'Qual princípio' (limite {MAX_PRINCIPLE_SHARE:.0%})")
    if share_long > MAX_EXTREME_SHARE:
        errors.append(f"[viés] certa é a única mais longa em {share_long:.0%} (limite {MAX_EXTREME_SHARE:.0%})")
    if share_short > MAX_EXTREME_SHARE:
        errors.append(f"[viés] certa é a única mais curta em {share_short:.0%} (limite {MAX_EXTREME_SHARE:.0%})")
    if top > MAX_POSITION_SHARE:
        errors.append(f"[viés] posição da certa {dict(sorted(pos.items()))} (maior fatia {top:.0%}, limite {MAX_POSITION_SHARE:.0%})")

    for e in errors:
        print(e)
    banks = Counter(q.get("bank") for q in qs)
    print(f"perguntas: {n} | decisões usadas: {len(per_decision)} de {len(known)} | bancos: {dict(banks)}")
    print("OK" if not errors else "REPROVADO")
    return 0 if not errors else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
