"""Imprime el plan de la composicion y los momentos que conviene capturar.

Uso:  python scripts/show_plan.py [--snapshots]
"""
from __future__ import annotations

import argparse

from common import WORK, read_json


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshots", action="store_true",
                    help="imprime solo la lista de tiempos, lista para --at")
    args = ap.parse_args()

    d = read_json(WORK / "composicion_reporte.json")

    # Momento representativo de cada visual: apenas pasada la entrada.
    momentos = []
    for v in d["visuales"]:
        momentos.append((round(v["start"] + min(0.9, (v["end"] - v["start"]) * 0.55), 2),
                         v["id"], v["tecnica"]))

    if args.snapshots:
        print(",".join(str(t) for t, _, _ in momentos))
        return

    print(f"{'visual':<12} {'técnica':<11} {'desde':>7} {'hasta':>7}  full  captura")
    for (t, vid, tec), v in zip(momentos, d["visuales"]):
        print(f"{vid:<12} {tec:<11} {v['start']:>7.2f} {v['end']:>7.2f}  "
              f"{'sí' if v['pantalla_completa'] else '  '}    {t}")
    print(f"\nEfectos ({len(d['efectos'])}):")
    for e in d["efectos"]:
        print(f"  {e['nombre']:<8} t={e['t']:>6.2f}  pista {e['track']}")
    print(f"\nContraste mínimo: {min(f['ratio'] for f in d['contraste'])}:1")
    print(f"Subtítulos: {d['subtitulos']} ({d['subtitulos_recortados']} recortados)")


if __name__ == "__main__":
    main()
