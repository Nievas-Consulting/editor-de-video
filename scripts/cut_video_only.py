"""Corta SOLO video con el mismo plan que apply_cut.py usa para el master.

Existe porque el archivo de pantalla va sin audio (el audio bueno es el de la
camara; si la pantalla lo trajera, al apilar los dos se escucharia doble) y
apply_cut.py mapea siempre una pista de audio.

Lo importante es que corta en los MISMOS tiempos que el master. Es la unica
forma de que los dos archivos se puedan apilar en el segundo cero: no alcanza
con que los dos esten sincronizados, tienen que perder los mismos cuadros.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--fuente", required=True)
    p.add_argument("--plan", required=True)
    p.add_argument("--salida", required=True)
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--preset", default="veryfast")
    p.add_argument("--crf", default="20")
    a = p.parse_args()

    seg = json.load(open(a.plan, encoding="utf-8"))["segmentos"]
    partes = "".join(
        f"[0:v]trim=start={s['ini']:.6f}:end={s['fin']:.6f},setpts=PTS-STARTPTS[v{i}];"
        for i, s in enumerate(seg))
    fc = (partes + "".join(f"[v{i}]" for i in range(len(seg)))
          + f"concat=n={len(seg)}:v=1:a=0[v]")

    destino = Path(a.salida)
    destino.parent.mkdir(parents=True, exist_ok=True)
    guion = destino.parent / f".filtro-{destino.stem}.txt"
    guion.write_text(fc, encoding="utf-8")
    r = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-stats",
         "-i", a.fuente, "-filter_complex_script", str(guion), "-map", "[v]",
         "-an", "-c:v", "libx264", "-preset", a.preset, "-crf", a.crf,
         "-pix_fmt", "yuv420p", "-r", str(a.fps),
         "-g", "30", "-keyint_min", "30", "-sc_threshold", "0",
         "-movflags", "+faststart", str(destino)])
    guion.unlink(missing_ok=True)
    if r.returncode:
        raise SystemExit("fallo el corte")
    print(f"-> {destino}")


if __name__ == "__main__":
    main()
