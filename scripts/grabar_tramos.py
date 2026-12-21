"""Graba todos los cuadros del tablero de una receta, en paralelo, leyendo sus tramos.

Lee `tramos.json` de la receta (lo escribe su armar_spec.py) y lanza un proceso de
`grabar.cjs` por tramo, mas uno por cada gancho:
  - `camara`            no se graba: ahi se ve el crudo
  - `tablero`/`partida` se graba con el alto que dice el spec
  - `llena`             se graba a pantalla completa (--alto=1920)

Cada tramo va ENTERO en un solo proceso: dos navegadores distintos pueden dibujar el mismo
plano quieto con un pixel de diferencia, y partido al medio eso se ve como un temblor. Entre
tramos no importa: el borde de un tramo siempre es un corte.

Uso: python scripts/grabar_tramos.py recetas/2026-09-24-pyme [--procesos 4]
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("receta")
    ap.add_argument("--procesos", type=int, default=4)
    a = ap.parse_args()
    r = Path(a.receta).resolve()
    tramos = json.load(open(r / "tramos.json", encoding="utf-8"))["tramos"]

    trabajos = []
    for t in tramos:
        if t["modo"] == "camara" or t["hasta"] <= t["desde"]:
            continue
        extra = ["--alto=1920"] if t["modo"] == "llena" else []
        trabajos.append(["node", "grabar.cjs", "spec_cuerpo.json", *extra, "cuadros",
                         str(t["desde"]), str(t["hasta"])])
    for gancho in sorted(r.glob("spec_hook*.json")):
        trabajos.append(["node", "grabar.cjs", gancho.name, "cuadros", "0", "99999"])

    print(f"{len(trabajos)} tramos a grabar en {r.name}")
    vivos, t0 = [], time.time()
    while trabajos or vivos:
        while trabajos and len(vivos) < a.procesos:
            cmd = trabajos.pop(0)
            log = open(r / f"g_{len(vivos)}_{int(time.time() * 1000) % 100000}.log", "w")
            vivos.append((subprocess.Popen(cmd, cwd=r, stdout=log, stderr=subprocess.STDOUT), cmd))
        for p, cmd in list(vivos):
            if p.poll() is not None:
                vivos.remove((p, cmd))
                estado = "ok" if p.returncode == 0 else f"FALLO ({p.returncode})"
                print(f"  {estado}: {' '.join(cmd[2:])}")
                if p.returncode != 0:
                    sys.exit(1)
        time.sleep(1)
    print(f"listo en {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
