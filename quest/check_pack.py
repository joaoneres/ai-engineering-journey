#!/usr/bin/env python3
"""Confere um pacote da quest: tamanho das alternativas e distribuição das respostas.

Uso: python3 quest/check_pack.py quest/junior/local/pack.json
Sai com código 1 se algo reprova.
"""
import json
import sys
from collections import Counter

MAX_CHAR_RATIO = 1.25   # maior alternativa / menor alternativa, em caracteres
MAX_WORD_DIFF = 3       # maior - menor, em palavras
MAX_EXTREME_SHARE = 0.35  # fatia em que a certa é a única mais longa, e a mesma para a única mais curta (acaso = 0,25)
MAX_POSITION_SHARE = 0.40  # fatia de uma mesma posição de resposta


def main(path):
    pack = json.load(open(path, encoding="utf-8"))
    qs = pack["questions"]
    bad = []
    longest = 0
    shortest = 0
    for q in qs:
        ch = q["choices"]
        chars = [len(c) for c in ch]
        words = [len(c.split()) for c in ch]
        problems = []
        if max(chars) / min(chars) > MAX_CHAR_RATIO:
            problems.append(f"caracteres {chars} (razão {max(chars)/min(chars):.2f} > {MAX_CHAR_RATIO})")
        if max(words) - min(words) > MAX_WORD_DIFF:
            problems.append(f"palavras {words} (diferença > {MAX_WORD_DIFF})")
        if chars[q["answer"]] == max(chars) and chars.count(max(chars)) == 1:
            longest += 1
        if chars[q["answer"]] == min(chars) and chars.count(min(chars)) == 1:
            shortest += 1
        if problems:
            bad.append((q["id"], problems))

    n = len(qs)
    share = longest / n if n else 0
    short_share = shortest / n if n else 0
    pos = Counter(q["answer"] for q in qs)
    top = max(pos.values()) / n if n else 0

    for qid, problems in bad:
        print(f"[tamanho] {qid}: " + "; ".join(problems))
    print(f"perguntas: {n} | fora do limite de tamanho: {len(bad)}")
    print(f"certa é a única mais longa: {longest}/{n} ({share:.0%}, limite {MAX_EXTREME_SHARE:.0%})")
    print(f"certa é a única mais curta: {shortest}/{n} ({short_share:.0%}, limite {MAX_EXTREME_SHARE:.0%})")
    print(f"posição da certa: {dict(sorted(pos.items()))} (maior fatia {top:.0%}, limite {MAX_POSITION_SHARE:.0%})")

    ok = not bad and share <= MAX_EXTREME_SHARE and short_share <= MAX_EXTREME_SHARE and top <= MAX_POSITION_SHARE
    print("OK" if ok else "REPROVADO")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
