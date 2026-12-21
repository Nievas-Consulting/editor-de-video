"""Las tres versiones de prueba de un reel: cada una con otro color y otra velocidad.

Para publicarlas como reels de prueba de Instagram (se muestran primero a quien no te sigue). Si salen iguales
al principal, Instagram las puede tomar como el mismo video: por eso cada una cambia el color Y la velocidad.
Cambiar solo el gancho no alcanza, porque el cuerpo sigue siendo el mismo. Lo que son y cómo se usan, en
`docs/reels-de-prueba.md`.

  versión 2: blanco y negro                         · velocidad 1,04
  versión 3: más saturada, con contraste y nítida    · velocidad 0,975
  versión 4: cálida, suave, con grano y 3 % de zoom  · velocidad 0,96

El principal no se toca y no se vuelve a cortar nada: se parte del video ya editado. Las tres quedan al lado del
principal con su nombre (`<nombre>-prueba-2-blanco-y-negro.mp4`, etc.). Si ya existen, no se pisan: se avisa.
Si al frenarlo un reel de menos de 90 s pasaría los 90 s, se usan 1,04 · 1,03 · 1,02.

Antes de dejar cada versión se comprueba: la duración que corresponde a su velocidad, el formato vertical
1080x1920, el mismo volumen que el principal (±0,5 LUFS), el pico por debajo de -1 dBFS y que se lea entera.
Si algo falla, no se entrega esa versión: queda con "_" adelante para mirarla.

Uso:  python scripts/versiones_prueba.py output/reel_final.mp4 [--solo 2,4]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

COLOR = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
VERSIONES = [
    ("2", "blanco-y-negro", "hue=s=0", ["-crf", "19"]),
    ("3", "saturada", "eq=saturation=1.4:contrast=1.08,unsharp=5:5:0.9", ["-crf", "19"]),
    ("4", "calida", "scale=1112:-2:flags=lanczos,crop=1080:1920,colorbalance=rm=0.05:gm=0.01:bm=-0.05:rh=0.03:bh=-0.03,"
                    "gblur=sigma=0.4,noise=alls=7:allf=t", ["-crf", "20", "-maxrate", "12M", "-bufsize", "24M"]),
]
VEL = (1.04, 0.975, 0.96)
VEL_TOPE = (1.04, 1.03, 1.02)
TOPE_S = 89.5


def sonda(f: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(f)],
                       capture_output=True, text=True, check=True)
    j = json.loads(r.stdout)
    v = next(s for s in j["streams"] if s["codec_type"] == "video")
    a = next((s for s in j["streams"] if s["codec_type"] == "audio"), None)
    return {"dur": float(j["format"]["duration"]), "w": int(v["width"]), "h": int(v["height"]),
            "v": v["codec_name"], "a": a["codec_name"] if a else None}


def sonoridad(f: Path) -> tuple[float, float]:
    r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", str(f), "-map", "0:a", "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True)
    cola = r.stderr[r.stderr.rfind("Summary:"):]
    i = float(re.search(r"I:\s+(-?[\d.]+) LUFS", cola).group(1))
    p = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", cola).group(1))
    return i, p


def se_lee_entera(f: Path) -> bool:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-f", "null", "-"], capture_output=True, text=True)
    return r.returncode == 0 and not r.stderr.strip()


def main() -> int:
    ap = argparse.ArgumentParser(description="Tres versiones de prueba de un reel, con otro color y otra velocidad.")
    ap.add_argument("video", help="el reel ya editado (vertical)")
    ap.add_argument("--solo", default="", help="números de las versiones a armar, por ejemplo 2,4")
    a = ap.parse_args()

    principal = Path(a.video).resolve()
    if not principal.exists():
        sys.exit(f"No encuentro {principal}")
    sp = sonda(principal)
    if not sp["a"]:
        sys.exit("El video no tiene audio: las versiones de prueba se arman sobre el reel terminado, con su sonido.")
    if (sp["w"], sp["h"]) != (1080, 1920):
        sys.exit(f"El video es {sp['w']}x{sp['h']}. Los reels de prueba son verticales (1080x1920): "
                 "se arman sobre el reel ya editado, no sobre un video horizontal.")

    d0 = sp["dur"]
    vel = VEL if (d0 >= 90 or d0 / min(VEL) < TOPE_S) else VEL_TOPE
    solo = {s.strip() for s in a.solo.split(",") if s.strip()}
    lo, _ = sonoridad(principal)
    fallo = False

    for (num, nombre, filtro, calidad), v in zip(VERSIONES, vel):
        if solo and num not in solo:
            continue
        final = principal.with_name(f"{principal.stem}-prueba-{num}-{nombre}.mp4")
        if final.exists():
            print(f"{final.name}: ya existe, no la piso. Bórrala o renómbrala si quieres rehacerla.")
            continue
        tmp = final.with_name("_" + final.name)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(principal),
                        "-vf", f"{filtro},setpts=PTS/{v},fps=30", "-af", f"atempo={v}", *calidad,
                        "-c:v", "libx264", "-preset", "medium", "-pix_fmt", "yuv420p", *COLOR,
                        "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", str(tmp)], check=True)
        sn = sonda(tmp)
        ln, pn = sonoridad(tmp)
        fallas = []
        if abs(sn["dur"] - d0 / v) > 0.15:
            fallas.append(f"dura {sn['dur']:.2f} s y tendría que durar {d0 / v:.2f}")
        if (sn["w"], sn["h"], sn["v"], sn["a"]) != (1080, 1920, "h264", "aac"):
            fallas.append(f"formato {sn['w']}x{sn['h']} {sn['v']}/{sn['a']}")
        if abs(ln - lo) > 0.5:
            fallas.append(f"volumen {ln} LUFS y el principal {lo}")
        if pn > -1.0:
            fallas.append(f"pico {pn} dBFS")
        if not se_lee_entera(tmp):
            fallas.append("no se lee entera")
        if fallas:
            fallo = True
            print(f"{final.name}: NO queda lista -> {'; '.join(fallas)}. Queda {tmp.name} para mirar.")
            continue
        tmp.replace(final)
        print(f"{final.name}: {nombre.replace('-', ' ')}, velocidad {v} -> {sn['dur']:.1f} s (principal {d0:.1f} s)")

    return 1 if fallo else 0


if __name__ == "__main__":
    sys.exit(main())
