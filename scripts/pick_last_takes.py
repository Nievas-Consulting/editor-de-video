"""Elige la ULTIMA toma completa de cada grupo repetido. Sin guion escrito.

Cubre el hueco que dejan los otros dos:

  - `select_takes.py` necesita guion: compara cada linea escrita a mano contra
    la transcripcion. Sirve para un reel corto donde se sabe que se quiso decir.
  - `clean_cut.py` no necesita guion, pero solo saca **silencios**: nunca corta
    habla. En material con tomas repetidas deja las 25 tomas del hook una atras
    de otra.

Este script sirve para lo del medio: material con tomas repetidas y sin guion
escrito. La regla sale de como se graba de verdad: se repite hasta que sale
bien, asi que **la buena es la ultima**. No es una adivinanza estadistica: es el
patron del material, y por eso la eleccion se imprime entera para revisarla
ANTES de cortar. La ultima palabra es de quien grabo, no del script.

## Como agrupa

1. Parte la transcripcion en **frases** por pausas (`--pausa`).
2. Junta frases consecutivas que son la misma toma. La comparacion no es
   simetrica a proposito: un intento trabado ("si tienes un equipo de ventas
   seguro todavia...") es un PREFIJO de la toma buena, no una frase parecida.
   Por eso se mide **contencion** (cuanto del mas corto esta en el mas largo) y
   no similitud pareja, que dejaria los intentos cortos afuera del grupo.
3. De cada grupo se queda con la ultima frase que llegue a `--completa` del
   largo de la mas larga del grupo. Asi un "si tienes un equipo de-" al final no
   le gana a la toma entera de tres frases antes.

## Lo que NO hace

Decidir que toma es mejor por como suena. Mide largo y posicion, nada mas. Si
una toma anterior estaba mejor dicha, eso se corrige a mano sobre el plan.

Uso:  python scripts/pick_last_takes.py [--desde 0] [--hasta 9999]
                                        [--pausa 0.45] [--similitud 0.62]
                                        [--completa 0.85] [--salida ...]
Sale: work/plan_corte.json  (mismo formato que select_takes.py)
"""
from __future__ import annotations

import argparse
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

from common import WORK, die, read_json, write_json

WORDS = WORK / "transcript" / "words.json"
PLAN = WORK / "plan_corte.json"

# Aire alrededor de cada toma. Los mismos que usa select_takes.py: sin esto el
# corte entra pisando la primera consonante y sale comiendose la ultima vocal.
PRE_ROLL = 0.14
POST_ROLL = 0.28


def normalizar(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return "".join(c for c in t if c.isalnum() or c.isspace()).strip()


def tokens(t: str) -> list[str]:
    return normalizar(t).split()


def contencion(a: list[str], b: list[str]) -> float:
    """Cuanto del mas corto aparece en el mas largo, en orden.

    Asimetrico a proposito: un intento trabado es un prefijo de la toma buena.
    `SequenceMatcher.ratio()` los daria como distintos porque castiga la
    diferencia de largo, que es justo lo que aquí NO importa.
    """
    corto, largo = (a, b) if len(a) <= len(b) else (b, a)
    if not corto:
        return 0.0
    m = SequenceMatcher(None, corto, largo)
    comun = sum(bloque.size for bloque in m.get_matching_blocks())
    return comun / len(corto)


def frases(palabras: list[dict], pausa: float) -> list[dict]:
    """Parte en frases donde hay un silencio de al menos `pausa`."""
    grupos: list[list[int]] = []
    actual: list[int] = []
    for i, w in enumerate(palabras):
        if actual and w["start"] - palabras[actual[-1]]["end"] >= pausa:
            grupos.append(actual)
            actual = []
        actual.append(i)
    if actual:
        grupos.append(actual)
    return [{"ini": palabras[g[0]]["start"], "fin": palabras[g[-1]]["end"],
             "texto": " ".join(palabras[i]["text"] for i in g),
             "tokens": tokens(" ".join(palabras[i]["text"] for i in g)),
             "idx": g}
            for g in grupos]


def agrupar(fs: list[dict], similitud: float) -> list[list[dict]]:
    """Junta frases consecutivas que son tomas de lo mismo.

    Se compara contra la frase MAS LARGA del grupo abierto, no contra la
    anterior: si no, una cadena de intentos cortos va corriendo la referencia y
    la toma entera termina cayendo en otro grupo.
    """
    grupos: list[list[dict]] = []
    for f in fs:
        if grupos:
            ref = max(grupos[-1], key=lambda x: len(x["tokens"]))
            if contencion(f["tokens"], ref["tokens"]) >= similitud:
                grupos[-1].append(f)
                continue
        grupos.append([f])
    return grupos


def elegir(grupo: list[dict], completa: float) -> dict:
    """La ULTIMA del grupo que llegue a `completa` del largo de la mas larga."""
    maximo = max(len(f["tokens"]) for f in grupo)
    piso = maximo * completa
    for f in reversed(grupo):
        if len(f["tokens"]) >= piso:
            return f
    return grupo[-1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--desde", type=float, default=0.0)
    ap.add_argument("--hasta", type=float, default=9e9)
    ap.add_argument("--pausa", type=float, default=0.45)
    ap.add_argument("--similitud", type=float, default=0.62)
    ap.add_argument("--completa", type=float, default=0.85)
    ap.add_argument("--salida", default=str(PLAN))
    args = ap.parse_args()

    datos = read_json(WORDS)
    palabras = datos["words"] if isinstance(datos, dict) else datos
    palabras = [w for w in palabras
                if args.desde <= (w["start"] + w["end"]) / 2 < args.hasta]
    if not palabras:
        die(f"No hay palabras entre {args.desde}s y {args.hasta}s.")

    fs = frases(palabras, args.pausa)
    grupos = agrupar(fs, args.similitud)
    elegidas = [elegir(g, args.completa) for g in grupos]

    # ── Segmentos, con aire y pegando los que quedan contiguos ──
    segmentos: list[dict] = []
    for n, f in enumerate(elegidas, 1):
        ini = max(args.desde, f["ini"] - PRE_ROLL)
        fin = f["fin"] + POST_ROLL
        if segmentos and ini <= segmentos[-1]["fin"] + 0.02:
            segmentos[-1]["fin"] = max(segmentos[-1]["fin"], fin)
            segmentos[-1]["lineas"].append(n)
        else:
            segmentos.append({"ini": round(ini, 3), "fin": round(fin, 3),
                              "lineas": [n]})

    t = 0.0
    for s in segmentos:
        s["n"] = len(s["lineas"])
        s["duracion"] = round(s["fin"] - s["ini"], 3)
        s["nuevo_ini"] = round(t, 3)
        t += s["duracion"]
        s["nuevo_fin"] = round(t, 3)

    tomas = [{"linea": n, "texto_guion": "(sin guion: última toma del grupo)",
              "score": 1.0, "cobertura": 1.0, "ratio_largo": 1.0,
              "palabras": len(f["tokens"]),
              "primera_palabra_start": f["ini"], "ultima_palabra_end": f["fin"],
              "texto_encontrado": f["texto"],
              "ini": round(max(args.desde, f["ini"] - PRE_ROLL), 3),
              "fin": round(f["fin"] + POST_ROLL, 3),
              "descartadas": len(g) - 1}
             for n, (f, g) in enumerate(zip(elegidas, grupos), 1)]

    original = palabras[-1]["end"] - palabras[0]["start"]
    plan = {
        "resumen": {"origen": "pick_last_takes (sin guion)",
                    "ventana": [args.desde, min(args.hasta, palabras[-1]["end"])],
                    "frases": len(fs), "grupos": len(grupos),
                    "lineas": len(elegidas), "segmentos": len(segmentos),
                    "duracion_original_s": round(original, 3),
                    "duracion_final_s": round(t, 3),
                    "recortado_s": round(original - t, 3),
                    "pre_roll_s": PRE_ROLL, "post_roll_s": POST_ROLL},
        "avisos": [], "tomas": tomas, "segmentos": segmentos,
        "parametros": {"pausa": args.pausa, "similitud": args.similitud,
                       "completa": args.completa},
    }
    write_json(Path(args.salida), plan)

    def fmt(s: float) -> str:
        return f"{int(s // 60)}:{s % 60:05.2f}"

    print(f"Ventana   : {fmt(args.desde)} → {fmt(min(args.hasta, palabras[-1]['end']))}")
    print(f"Frases    : {len(fs)} → {len(grupos)} grupos de tomas")
    print(f"Duración  : {original:.1f}s → {t:.1f}s (recorta {original - t:.1f}s)")
    print(f"Segmentos : {len(segmentos)}\n")
    for tm in tomas:
        desc = f"  (descarta {tm['descartadas']})" if tm["descartadas"] else ""
        print(f"  {tm['linea']:3d}. {fmt(tm['ini'])} → {fmt(tm['fin'])}{desc}")
        print(f"       {tm['texto_encontrado'][:150]}")
    print(f"\n-> {args.salida}")


if __name__ == "__main__":
    main()
