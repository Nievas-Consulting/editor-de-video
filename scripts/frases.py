"""Parte la transcripcion en FRASES y elige la ultima toma COMPLETA de cada una.

Por que existe (el error que arregla)
-------------------------------------
`group_by_pauses.py` y `pick_last_takes.py` parten por PAUSAS, y una pausa no es
el final de una frase: quien habla respira en el medio de una oracion todo el tiempo,
que es lo normal al hablar. Elegir "la ultima toma" sobre bloques de pausa elige
el ultimo PEDAZO, no la ultima frase, y el corte queda con frases partidas al
aire ("...eso mismo dentro de 30 minutos va a || Y la segunda es que"). Paso de
verdad: los dos cortes del 31/08 salieron con 11 y 18 empalmes rotos.

La unidad tiene que ser la frase. AssemblyAI devuelve el texto puntuado en cada
palabra (`punctuate=True`), asi que la frase se arma leyendo esa puntuacion.

Que hace
--------
1. Arma frases: cierra donde una palabra termina en `.`, `?` o `!`. Tambien
   cierra en una raya larga (U+2014, que es como el ASR marca que alguien se corto)
   y cuando hay un silencio largo sin puntuacion: las dos cosas son un intento
   abandonado.
2. Marca cada frase como COMPLETA o no. Una frase incompleta **nunca** puede
   ganar, aunque sea la ultima: es justamente el intento fallido.
3. Agrupa frases consecutivas que son intentos de la misma frase. Compara por
   **contencion** (cuanto del mas corto esta en el mas largo) y no por similitud
   pareja, porque un intento trabado es un PREFIJO de la frase buena.
4. De cada grupo se queda con la ultima COMPLETA que llegue a `--completa` del
   largo de la mas larga del grupo.

Uso:  python scripts/frases.py [--words work/transcript/words.json]
                               [--pausa-corte 1.2] [--similitud 0.62]
                               [--completa 0.80] [--guion work/guion-auto.txt]
Sale: listado por consola y, con --guion, un archivo con una frase por linea
      listo para revisar a mano y pasarle a `select_takes.py`.
"""
from __future__ import annotations

import argparse
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

from common import WORK, die, read_json

WORDS = WORK / "transcript" / "words.json"

CIERRA = (".", "?", "!", "…")
CORTADA = ("\u2014", "-", "\u2013")   # raya larga, guion y raya media: como el ASR marca una palabra cortada


def normalizar(t: str) -> list[str]:
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.findall(r"[a-z0-9ñ]+", t)


def contencion(a: list[str], b: list[str]) -> float:
    corto, largo = (a, b) if len(a) <= len(b) else (b, a)
    if not corto:
        return 0.0
    m = SequenceMatcher(None, corto, largo)
    return sum(bl.size for bl in m.get_matching_blocks()) / len(corto)


def armar_frases(words: list[dict], pausa_corte: float) -> list[dict]:
    """Frases con su tiempo, su texto y si estan completas."""
    frases, actual = [], []
    for i, w in enumerate(words):
        actual.append(w)
        texto = w["text"].strip()
        limpio = texto.rstrip('"\u201d\u201c\')')
        siguiente = words[i + 1] if i + 1 < len(words) else None
        hueco = (siguiente["start"] - w["end"]) if siguiente else 9e9

        cierra_punto = limpio.endswith(CIERRA)
        cortada = limpio.endswith(CORTADA)
        # Un silencio largo sin puntuacion es un intento abandonado.
        abandonada = hueco >= pausa_corte and not cierra_punto

        if cierra_punto or cortada or abandonada or siguiente is None:
            crudo = " ".join(x["text"] for x in actual)
            frases.append({
                "ini": actual[0]["start"], "fin": actual[-1]["end"],
                "texto": crudo, "tokens": normalizar(crudo),
                "completa": bool(cierra_punto),
                "motivo_corte": ("punto" if cierra_punto else
                                 "guion largo" if cortada else
                                 "silencio de %.2fs sin puntuacion" % hueco),
                "hueco_siguiente": round(min(hueco, 99.0), 3),
            })
            actual = []
    return [f for f in frases if f["tokens"]]


def agrupar(frases: list[dict], similitud: float) -> list[list[dict]]:
    """Junta frases consecutivas que son intentos de lo mismo.

    Se compara contra la frase MAS LARGA del grupo abierto: una cadena de
    intentos cortos iria corriendo la referencia y la frase entera terminaria
    cayendo en otro grupo.
    """
    grupos: list[list[dict]] = []
    for f in frases:
        if grupos:
            ref = max(grupos[-1], key=lambda x: len(x["tokens"]))
            if contencion(f["tokens"], ref["tokens"]) >= similitud:
                grupos[-1].append(f)
                continue
        grupos.append([f])
    return grupos


def elegir(grupo: list[dict], completa: float) -> tuple[dict | None, str]:
    """La ULTIMA COMPLETA del grupo que llegue a `completa` del largo maximo."""
    maximo = max(len(f["tokens"]) for f in grupo)
    piso = maximo * completa
    for f in reversed(grupo):
        if f["completa"] and len(f["tokens"]) >= piso:
            return f, "ultima completa"
    for f in reversed(grupo):
        if f["completa"]:
            return f, "ultima completa (mas corta que el piso)"
    return None, "NINGUNA COMPLETA en el grupo"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--words", default=str(WORDS))
    ap.add_argument("--pausa-corte", type=float, default=1.2)
    ap.add_argument("--similitud", type=float, default=0.62)
    ap.add_argument("--completa", type=float, default=0.80)
    ap.add_argument("--guion", default=None,
                    help="escribe las frases elegidas, una por linea")
    args = ap.parse_args()

    datos = read_json(Path(args.words))
    words = datos["words"] if isinstance(datos, dict) else datos
    if not words:
        die("La transcripcion no tiene palabras.")

    frases = armar_frases(words, args.pausa_corte)
    grupos = agrupar(frases, args.similitud)

    completas = sum(1 for f in frases if f["completa"])
    print(f"{len(frases)} frases ({completas} completas, "
          f"{len(frases) - completas} cortadas) -> {len(grupos)} grupos\n")

    elegidas = []
    for n, g in enumerate(grupos, 1):
        f, motivo = elegir(g, args.completa)
        marca = "" if f else "   <<< SIN FRASE COMPLETA"
        cab = f"[{n:>3}] {len(g)} intento(s){marca}"
        print(cab)
        for x in g:
            aqui = ">" if (f is not None and x is f) else " "
            est = "ok " if x["completa"] else "COR"
            print(f"   {aqui} {est} {x['ini']:8.2f}-{x['fin']:8.2f}  {x['texto'][:150]}")
        if f:
            elegidas.append(f)
        print()

    dur = sum(f["fin"] - f["ini"] for f in elegidas)
    print("=" * 70)
    print(f"{len(elegidas)} frases elegidas - {dur:.1f}s de habla "
          f"(el crudo dura {words[-1]['end']:.1f}s)")
    sin = [n for n, g in enumerate(grupos, 1) if elegir(g, args.completa)[0] is None]
    if sin:
        print(f"Grupos sin ninguna frase completa: {sin}")

    if args.guion:
        p = Path(args.guion)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("\n".join(f["texto"] for f in elegidas) + "\n",
                     encoding="utf-8")
        print(f"-> {p}")


if __name__ == "__main__":
    main()
