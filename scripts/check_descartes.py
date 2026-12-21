"""Lista lo que se dijo en el crudo y NO entro en el guion. El control de
"no dejes ninguna frase afuera".

`select_takes.py` garantiza que toda linea del guion aparece en el video. Este
control mira al reves: agarra el crudo entero, saca lo que ya esta cubierto por
alguna linea del guion, y muestra lo que queda. Casi todo lo que queda son tomas
falladas (que es exactamente lo que hay que descartar), pero si el creador dijo algo
que el guion no contempla, aparece aquí y no en el video.

Como decide que un bloque "ya esta cubierto": compara el bloque contra cada linea
del guion por contencion de n-gramas de 4 palabras. Un intento fallido es un
PREFIJO de la toma buena, asi que queda cubierto por la misma linea; una frase
que el guion no tiene no comparte casi nada con ninguna.

Uso:  python scripts/check_descartes.py --words work/lote-0815/v1/words.json \
                                        --guion work/lote-0815/v1/guion-final.txt
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path

PAUSA = 0.6      # separa bloques de habla
MIN_PALABRAS = 6  # mas corto que esto es una muletilla, no una frase
CUBIERTO = 0.55   # fraccion de 3-gramas del bloque que alguna linea ya tiene
N = 3

# El ASR oye siempre lo mismo mal, y cada error rompe todos los n-gramas que
# tocan esa palabra: sin esta tabla el control marcaba 26 bloques de 48 en
# 0815.mp4, todos falsos. Se unifica hacia como se escribe en el guion.
ALIAS = {
    "cloud": "claude", "claudio": "claude", "cloudmem": "claudemem",
    "sueldo": "suelto", "git": "kit", "ia": "ai",
}


def norm(t: str) -> list[str]:
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return [ALIAS.get(p, p) for p in re.sub(r"[^a-z0-9 ]+", " ", t).split()]


def gramas(pal: list[str], n: int = N) -> set[str]:
    return {" ".join(pal[i:i + n]) for i in range(len(pal) - n + 1)}


def bloques_de(words: list[dict]) -> list[dict]:
    out, cur = [], []
    for x in words:
        if cur and x["start"] - cur[-1]["end"] >= PAUSA:
            out.append(cur)
            cur = []
        cur.append(x)
    if cur:
        out.append(cur)
    return [{"ini": b[0]["start"], "fin": b[-1]["end"],
             "texto": " ".join(w["text"] for w in b)} for b in out]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--words", required=True)
    ap.add_argument("--guion", required=True)
    args = ap.parse_args()

    words = json.loads(Path(args.words).read_text(encoding="utf-8"))
    lineas = [ln.strip() for ln in Path(args.guion).read_text(encoding="utf-8").splitlines()
              if ln.strip() and not ln.strip().startswith("#")]
    gr_lineas = [gramas(norm(ln)) for ln in lineas]

    sueltos = []
    for b in bloques_de(words):
        pal = norm(b["texto"])
        if len(pal) < MIN_PALABRAS:
            continue
        g = gramas(pal)
        if not g:
            continue
        mejor = max((len(g & gl) / len(g) for gl in gr_lineas), default=0.0)
        if mejor < CUBIERTO:
            sueltos.append((mejor, b))

    print(f"Guion: {len(lineas)} lineas · crudo: {len(bloques_de(words))} bloques de habla")
    if not sueltos:
        print("\nNada dicho en el crudo queda fuera del guion.")
        return
    print(f"\n{len(sueltos)} bloque(s) del crudo NO cubiertos por ninguna linea "
          f"(cobertura < {CUBIERTO:.0%}). Revisar si alguno es contenido de verdad:\n")
    for cob, b in sueltos:
        print(f"  [{b['ini']:7.2f}-{b['fin']:7.2f}]  cobertura {cob:.0%}")
        print(f"      {b['texto'][:220]}")


if __name__ == "__main__":
    main()
