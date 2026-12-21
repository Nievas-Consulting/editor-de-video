"""Graba el pizarrón de todas las partes cuadro por cuadro, en paralelo: cada gancho y el cuerpo,
partidos en tramos de 600 cuadros. Como render(t) deja la página en el estado exacto del segundo t,
los tramos no dependen entre sí.

Uso: python grabar_todo.py [--procesos 4]
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import linea as L

AQUI = Path(__file__).parent
FPS = 30
TRAMO = 600


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--procesos", type=int, default=4)
    a = ap.parse_args()
    trabajos = []
    for parte in L.PARTES:
        spec = f"spec_{parte}.json"
        n = int(round(json.load(open(AQUI / spec, encoding="utf-8"))["fin"] * FPS)) + 2
        for d in range(0, n, TRAMO):
            trabajos.append(["node", "grabar.cjs", spec, "cuadros", str(d), str(min(n, d + TRAMO))])
    print(len(trabajos), "tramos")
    vivos, t0 = [], time.time()
    while trabajos or vivos:
        while trabajos and len(vivos) < a.procesos:
            cmd = trabajos.pop(0)
            vivos.append((subprocess.Popen(cmd, cwd=AQUI, stdout=subprocess.DEVNULL), cmd))
        for p, cmd in list(vivos):
            if p.poll() is not None:
                vivos.remove((p, cmd))
                print(f"  {'ok' if p.returncode == 0 else 'FALLO'}: {' '.join(cmd[2:])}", flush=True)
                if p.returncode:
                    sys.exit(1)
        time.sleep(1)
    print(f"listo en {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
