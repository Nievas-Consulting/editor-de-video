"""Muestra que hay pegado a cada borde de corte, en el original.

Sirve para entender por que un corte suena trabado: lista las palabras vecinas
al inicio y al fin de cada segmento, y cuanto silencio real las separa del
material que quedo adentro.

Uso:  python scripts/inspect_borders.py [--linea N] [--margen 4]
"""
from __future__ import annotations

import argparse

from common import WORK, fmt_ts, read_json

PLAN = WORK / "plan_corte.json"
WORDS = WORK / "transcript" / "words.json"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--linea", type=int, action="append",
                    help="solo estas lineas (repetible)")
    ap.add_argument("--margen", type=float, default=4.0,
                    help="segundos de contexto a cada lado")
    args = ap.parse_args()

    plan = read_json(PLAN)
    words = read_json(WORDS)

    for seg in plan["segmentos"]:
        if args.linea and not set(seg["lineas"]) & set(args.linea):
            continue
        ini, fin = seg["ini"], seg["fin"]
        print("=" * 78)
        print(f"SEGMENTO {seg['n']}  lineas {seg['lineas']}  "
              f"{fmt_ts(ini)} → {fmt_ts(fin)}  ({seg['duracion']:.2f}s)")
        print("=" * 78)
        for w in words:
            if w["end"] < ini - args.margen or w["start"] > fin + args.margen:
                continue
            dentro = ini <= (w["start"] + w["end"]) / 2 < fin
            # Cuanto de la palabra queda dentro del corte
            solape = max(0.0, min(w["end"], fin) - max(w["start"], ini))
            largo = w["end"] - w["start"]
            frac = solape / largo if largo > 0 else 0.0
            if frac == 0:
                marca = "     "
            elif frac >= 0.999:
                marca = "  IN "
            else:
                marca = " ¡¡¡ "   # palabra partida por el borde: se oye a medias
            print(f"{marca}{w['start']:8.3f} → {w['end']:8.3f}  "
                  f"{'dentro' if dentro else '      '}  "
                  f"{'' if frac in (0.0, 1.0) else f'{frac:.0%} audible  '}"
                  f"{w['text']}")
        print()


if __name__ == "__main__":
    main()
