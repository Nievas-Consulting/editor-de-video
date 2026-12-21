"""Busca frases repetidas DENTRO de una version ya armada.

Es el control de un pedido clave: "no repitas frases". `verify_cut.py` mira
si el video dice lo que dice el guion; este mira si el guion: y por lo tanto el
video: se repite a si mismo. Son dos preguntas distintas: un corte puede ser
100% fiel al guion y aun asi sonar repetido, que es justo lo que pasaba.

Reporta n-gramas de 4 a 8 palabras que aparecen mas de una vez, quedandose con
el mas largo de cada familia (si se repite "te tiene que dar" tambien se repiten
sus pedazos de 4; interesa el grande).

Las muletillas de arranque de frase repetidas a proposito por el guion ("la
primera", "la segunda") no se filtran a mano: se filtran solas porque se piden
minimo 4 palabras y esos arranques cambian a partir de la tercera.

Uso:  python scripts/check_repeticiones.py work/lote-0815/v1/guion-hook1.txt [...]
      python scripts/check_repeticiones.py --min 5 archivo.txt
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from pathlib import Path

MIN_N = 4
MAX_N = 8


def norm(t: str) -> list[str]:
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]+", " ", t).split()


def repetidos(palabras: list[str], min_n: int, max_n: int) -> list[tuple[str, int]]:
    hallados: dict[str, int] = {}
    for n in range(max_n, min_n - 1, -1):
        for i in range(len(palabras) - n + 1):
            frag = " ".join(palabras[i:i + n])
            hallados[frag] = hallados.get(frag, 0) + 1
    repes = {f: c for f, c in hallados.items() if c > 1}
    # quedarse con el mas largo de cada familia: si un fragmento esta contenido
    # en otro repetido, el chico es ruido del grande
    grandes = sorted(repes, key=lambda f: -len(f.split()))
    limpio = []
    for f in grandes:
        if not any(f in g and f != g for g in limpio):
            limpio.append(f)
    return sorted(((f, repes[f]) for f in limpio), key=lambda x: -len(x[0].split()))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("archivos", nargs="+")
    ap.add_argument("--min", type=int, default=MIN_N)
    ap.add_argument("--max", type=int, default=MAX_N)
    args = ap.parse_args()

    total = 0
    for ruta in map(Path, args.archivos):
        texto = " ".join(ln for ln in ruta.read_text(encoding="utf-8").splitlines()
                         if ln.strip() and not ln.strip().startswith("#"))
        repes = repetidos(norm(texto), args.min, args.max)
        estado = f"{len(repes)} repetici" + ("ón" if len(repes) == 1 else "ones")
        print(f"{ruta.name:24} {estado if repes else 'limpio'}")
        for f, c in repes:
            print(f"    ×{c}  «{f}»")
        total += len(repes)

    print(f"\nTOTAL: {total} repetición(es) en {len(args.archivos)} archivo(s)")
    sys.exit(1 if total else 0)


if __name__ == "__main__":
    main()
