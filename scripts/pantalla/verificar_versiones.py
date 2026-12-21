"""Verifica versiones verticales ya renderizadas, antes de mirarlas a ojo.

Por cada video: formato (ancho, alto, cuadros, si tiene audio), una hoja de 8 cuadros sacados del
video final y el temblor de la franja de pantalla (pares de cuadros consecutivos que se corren 1 px
o más, medido por correlación de fase). Al final, si las duraciones son todas distintas: las
plataformas toman como repetidas dos versiones que duran exactamente lo mismo.

El temblor cuenta también los movimientos de cámara a propósito: lo que importa es que en una
pieza con planos quietos dé cerca de cero. Si da alto en todos los pares, la grabación se recortó
en el navegador (ver grabar_web.mjs).

Uso:
    python scripts/pantalla/verificar_versiones.py v1.mp4 v2.mp4 [--y-pantalla 318 --alto-pantalla 626] [--hojas carpeta]
"""
import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image


def probe(v):
    r = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                            "format=duration:stream=codec_type,width,height,nb_frames",
                                            "-of", "json", str(v)]))
    vs = next(s for s in r["streams"] if s["codec_type"] == "video")
    return (float(r["format"]["duration"]), vs["width"], vs["height"], int(vs.get("nb_frames", 0)),
            any(s["codec_type"] == "audio" for s in r["streams"]))


def cuadros(v, t, n, w, h):
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(v), "-frames:v", str(n),
                                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
    tam = w * h * 3
    return [Image.frombytes("RGB", (w, h), raw[k * tam:(k + 1) * tam]) for k in range(len(raw) // tam)]


def salto(a, b):
    """desplazamiento (px) entre dos imágenes por correlación de fase"""
    fa = np.fft.fft2(np.asarray(a.convert("L"), float))
    fb = np.fft.fft2(np.asarray(b.convert("L"), float))
    r = fa * np.conj(fb)
    r /= np.abs(r) + 1e-9
    c = np.abs(np.fft.ifft2(r))
    y, x = np.unravel_index(c.argmax(), c.shape)
    h, w = c.shape
    return (x if x < w / 2 else x - w, y if y < h / 2 else y - h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("videos", nargs="+")
    ap.add_argument("--y-pantalla", type=int, default=318)
    ap.add_argument("--alto-pantalla", type=int, default=626)
    ap.add_argument("--hojas", default=None, help="carpeta para las hojas (por defecto, al lado de cada video)")
    a = ap.parse_args()
    durs = []
    for v in map(Path, a.videos):
        d, w, h, nf, audio = probe(v)
        durs.append(round(d, 2))
        print(f"{v.name}: {d:.2f} s · {w}x{h} · {nf} cuadros · audio {'sí' if audio else 'NO'}")
        ts = [0.3, d * 0.06, d * 0.10, d * 0.13, d * 0.35, d * 0.55, d * 0.8, max(0.0, d - 1)]
        cw, ch = 360, int(360 * h / w)
        hoja = Image.new("RGB", (len(ts) * cw, ch))
        for i, t in enumerate(ts):
            hoja.paste(cuadros(v, t, 1, w, h)[0].resize((cw, ch)), (i * cw, 0))
        carpeta = Path(a.hojas) if a.hojas else v.parent
        carpeta.mkdir(parents=True, exist_ok=True)
        hoja.save(carpeta / f"hoja_{v.stem}.jpg", quality=88)
        saltos = pares = 0
        for t in np.linspace(d * 0.2, d * 0.9, 20):
            fr = [f.crop((0, a.y_pantalla, w, a.y_pantalla + a.alto_pantalla)) for f in cuadros(v, t, 3, w, h)]
            for x, y in zip(fr, fr[1:]):
                dx, dy = salto(x, y)
                pares += 1
                saltos += (abs(dx) + abs(dy)) >= 1
        print(f"  saltos de píxel en la franja: {saltos}/{pares} (incluye movimientos de cámara intencionales)"
              f" · hoja: {carpeta / f'hoja_{v.stem}.jpg'}")
    print("duraciones:", durs, "· todas distintas:", len(set(durs)) == len(durs))


if __name__ == "__main__":
    main()
