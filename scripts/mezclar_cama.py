"""Normaliza la voz y le pone una cama de musica debajo, midiendo, no a ojo.

Dos decisiones que se toman con numeros y no con el oido:

NIVEL DE LA VOZ. Las exportaciones de CapCut de este proyecto vienen cerca de
-34 LUFS y las plataformas trabajan alrededor de -14. Sin subirlo, el reel suena
flojo al lado de cualquier otro del feed. El objetivo por defecto es -16 y no
-14 a proposito: medido el 2026-09-11 sobre este material, -14 le come 1,2 LU de
rango dinamico y -16 le come 0,9. La diferencia de sonoridad es minima y la de
respiracion no.

NIVEL DE LA CAMA. Va `--bajo` LU por debajo de la voz YA normalizada, medido en
LUFS integrado y no en pico: un pico dice cuan fuerte suena un golpe, y una cama
es senal continua, lo que se percibe de ella es su sonoridad. Son los mismos 15
LU que usa build_composition.py para los videos largos.

Uso:
  python scripts/mezclar_cama.py --voz voz.wav --musica cama.mp3 --salida mezcla.wav
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path


def corre(cmd: list[str]) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"fallo: {' '.join(cmd[:8])}...\n{r.stderr[-1500:]}")
    return r


def lufs(path: Path) -> float:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path),
                        "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
                       capture_output=True, text=True)
    vals = [l for l in r.stderr.splitlines() if l.strip().startswith("I:") and "LUFS" in l]
    if not vals:
        raise SystemExit(f"no pude medir la sonoridad de {path}")
    return float(vals[-1].split("I:")[1].replace("LUFS", "").strip())


def duracion(path: Path) -> float:
    r = corre(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "csv=p=0", str(path)])
    return float(r.stdout.strip())


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--voz", required=True)
    p.add_argument("--musica", required=True)
    p.add_argument("--salida", required=True)
    p.add_argument("--lufs", type=float, default=-16.0, help="objetivo de la voz")
    p.add_argument("--tp", type=float, default=-1.5, help="pico real maximo, dBTP")
    p.add_argument("--bajo", type=float, default=15.0, help="LU de la cama bajo la voz")
    p.add_argument("--fade-in", type=float, default=0.6)
    p.add_argument("--fade-out", type=float, default=1.5)
    a = p.parse_args()

    voz, mus, salida = Path(a.voz), Path(a.musica), Path(a.salida)
    tmp = salida.parent
    dur = duracion(voz)

    # voz: loudnorm en dos pasadas (la de una pasada no acierta el objetivo)
    r = corre(["ffmpeg", "-hide_banner", "-i", str(voz), "-af",
               f"loudnorm=I={a.lufs}:TP={a.tp}:LRA=7:print_format=json", "-f", "null", "-"])
    m = json.loads(re.search(r"\{[^{}]*\}", r.stderr, re.S).group(0))
    voz_n = tmp / f"_{salida.stem}-voz.wav"
    corre(["ffmpeg", "-v", "error", "-y", "-i", str(voz), "-af",
           f"loudnorm=I={a.lufs}:TP={a.tp}:LRA=7:measured_I={m['input_i']}:"
           f"measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:"
           f"measured_thresh={m['input_thresh']}:linear=true",
           "-ar", "48000", str(voz_n)])
    voz_lufs = lufs(voz_n)

    # cama: recortada al largo de la voz, con los fundidos horneados
    cama = tmp / f"_{salida.stem}-cama.wav"
    corre(["ffmpeg", "-v", "error", "-y", "-t", f"{dur:.6f}", "-i", str(mus), "-af",
           f"afade=t=in:st=0:d={a.fade_in},"
           f"afade=t=out:st={max(0.0, dur - a.fade_out):.3f}:d={a.fade_out}",
           "-ar", "48000", str(cama)])
    ganancia = (voz_lufs - a.bajo) - lufs(cama)

    corre(["ffmpeg", "-v", "error", "-y", "-i", str(voz_n), "-i", str(cama),
           "-filter_complex",
           f"[1:a]volume={ganancia:.2f}dB[c];"
           f"[0:a][c]amix=inputs=2:duration=first:normalize=0,"
           f"alimiter=limit={10 ** (a.tp / 20):.4f}:level=disabled[a]",
           "-map", "[a]", "-ar", "48000", str(salida)])
    voz_n.unlink(missing_ok=True)
    cama.unlink(missing_ok=True)

    print(f"voz   {lufs(voz):7.2f} -> {voz_lufs:7.2f} LUFS")
    print(f"cama  ganancia {ganancia:+6.2f} dB para quedar {a.bajo:.0f} LU debajo")
    print(f"final {lufs(salida):7.2f} LUFS   -> {salida}")


if __name__ == "__main__":
    main()
