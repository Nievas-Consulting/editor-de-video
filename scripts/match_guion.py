"""Empareja cada crudo del lote con el guion escrito que le corresponde.

El lote de 0815 son 4 archivos con nombre de fecha (`0815(1).mp4`) y 6 guiones
candidatos en el proyecto `contenido`. El nombre del archivo no dice cual es.

La regla: se compara el texto transcrito del crudo contra los HOOKS de cada
guion. Los hooks son la parte mas distintiva: cada guion tiene los suyos, y no
se parecen entre guiones: y ademas estan al principio, que es donde el crudo
tiene menos ruido de tomas falladas.

No se compara contra el cuerpo: el cuerpo de dos guiones del mismo molde
comparte frases ("Guarda este video para cuando lo vayas a instalar") y eso
ensucia el puntaje.

Uso:  python scripts/match_guion.py work/lote-0815/v1/words.json [...]
"""
from __future__ import annotations

import re
import sys
import unicodedata
from difflib import SequenceMatcher
import os
from pathlib import Path

PIEZAS = Path(os.environ.get("GUIONES_DIR", Path(__file__).resolve().parents[1] / "guiones"))


def norm(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]+", " ", t)


def hooks_de(md: Path) -> list[str]:
    """El texto de los 4 hooks: entre '## LOS 4 HOOKS' y el '---' que lo cierra."""
    txt = md.read_text(encoding="utf-8")
    m = re.search(r"##\s*LOS 4 HOOKS(.*?)\n---", txt, re.S)
    if not m:
        return []
    bloque = m.group(1)
    # fuera lo que no se dice a camara: encabezados, notas, citas del original
    lineas = []
    for ln in bloque.splitlines():
        s = ln.strip()
        if not s or s.startswith(("**HOOK", "*(", "⚠️", "#")):
            continue
        if s.startswith("**") and s.endswith("**"):
            continue
        lineas.append(re.sub(r"\*\*", "", s))
    return lineas


def texto_de(words_json: Path, n: int = 900) -> str:
    import json
    w = json.loads(words_json.read_text(encoding="utf-8"))
    return " ".join(x["text"] for x in w[:n])


def puntaje(crudo: str, hooks: list[str]) -> float:
    """Cuanto del texto de los hooks aparece en el crudo, por bloques de 5 palabras."""
    c = norm(crudo)
    aciertos = total = 0
    for h in hooks:
        pal = norm(h).split()
        for i in range(0, max(1, len(pal) - 4), 3):
            frag = " ".join(pal[i:i + 5])
            if len(frag.split()) < 4:
                continue
            total += 1
            if frag in c or SequenceMatcher(None, frag, c).find_longest_match(
                    0, len(frag), 0, len(c)).size >= len(frag) * 0.8:
                aciertos += 1
    return aciertos / total if total else 0.0


def main() -> None:
    guiones = sorted(PIEZAS.glob("*.md"))
    if not guiones:
        sys.exit(f"No hay guiones en {PIEZAS}")

    for wj in map(Path, sys.argv[1:]):
        crudo = texto_de(wj)
        filas = [(puntaje(crudo, hooks_de(g)), g.stem) for g in guiones]
        filas.sort(reverse=True)
        print(f"\n=== {wj.parent.name} ===")
        for p, nombre in filas:
            marca = "  <<<" if p == filas[0][0] and p > 0.3 else ""
            print(f"  {p:5.2f}  {nombre}{marca}")


if __name__ == "__main__":
    main()
