"""Cuanto se mueve la pantalla en cada segundo, sobre la linea de la camara.

Existe por una diferencia entre este material y un reel. En un reel, silencio es
aire muerto y se saca sin pensarlo. En una grabacion de pantalla, el silencio
muchas veces es el momento en que hace algo: mueve el mouse, escribe, espera que
cargue. Sacar ese silencio no saca aire, saca la demostracion, y el que mira ve
la pantalla pegar un salto.

Devuelve una senal de movimiento por cuadro (diferencia media entre cuadros
consecutivos, en escala de gris a baja resolucion) para que el plan de corte
pueda preguntarle antes de tirar un hueco.
"""
from __future__ import annotations

import argparse
import json
import subprocess

import numpy as np

W, H = 160, 90


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--video", required=True)
    p.add_argument("--salida", required=True)
    p.add_argument("--fps", type=float, default=5.0)
    a = p.parse_args()

    proc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-i", a.video,
         "-vf", f"fps={a.fps},scale={W}:{H}", "-pix_fmt", "gray",
         "-f", "rawvideo", "-"],
        stdout=subprocess.PIPE)
    n = W * H
    prev, mov = None, []
    while True:
        buf = proc.stdout.read(n)
        if len(buf) < n:
            break
        f = np.frombuffer(buf, dtype=np.uint8).astype(np.float32)
        mov.append(0.0 if prev is None else float(np.abs(f - prev).mean()))
        prev = f
    proc.wait()

    m = np.array(mov)
    json.dump({"fps": a.fps, "movimiento": [round(float(x), 3) for x in m]},
              open(a.salida, "w", encoding="utf-8"))
    q = np.percentile(m, [50, 75, 90, 95, 99])
    print(f"{len(m)} cuadros a {a.fps} fps ({len(m)/a.fps:.1f} s)")
    print(f"mediana {q[0]:.3f}  p75 {q[1]:.3f}  p90 {q[2]:.3f}  "
          f"p95 {q[3]:.3f}  p99 {q[4]:.3f}  max {m.max():.3f}")
    for u in (0.5, 1.0, 2.0, 5.0):
        print(f"  cuadros con movimiento > {u:4.1f}: {int((m > u).sum()):5d}  "
              f"({100*(m>u).mean():5.1f}%)")


if __name__ == "__main__":
    main()
