"""Arma un clip de pantalla con capturas fijas de tu propio navegador.

Para las páginas que no se pueden grabar con capturar_web.cjs (las que piden verificación anti-robots,
o las que solo ves con tu sesión en tu navegador): sacas una captura de cada página, con los datos
sensibles ya tapados o marcados para difuminar, y este script las une en un clip de 1920x1080 con un
fundido corto entre una y otra. Si la captura no es 16:9, se toma un recorte de 16:9 (desde
"recorte_x") y se lleva a 1920x1080 sin deformar.

Guion JSON:
  {"clip": "banco-movimientos", "duracion": 9,
   "recorte_x": 0,                                     # opcional: desde dónde se recorta a lo ancho
   "fotos": [{"imagen": "a.png", "hasta": 4.5},         # cada captura hasta su segundo
             {"imagen": "b.png", "blur": [[x, y, w, h]]}],
   "blur": [[x, y, w, h]],                              # para todas las capturas, en píxeles de la captura
   "cajas": {"saldo": [x, y, w, h]}}                    # opcional: las que después resalta plano_s.py,
                                                        # en píxeles de la PRIMERA captura

Uso: python scripts/pantalla/armar_fotos.py <guion.json> [--salida carpeta]
     -> <clip>.mp4 y <clip>.json (con las cajas pasadas a 1920x1080) junto al guion o en --salida.
Las rutas de las imágenes son relativas a la carpeta del guion. Solo usa ffmpeg y Pillow.
"""
import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageFilter

W, H, FPS, FUNDIDO = 1920, 1080, 30, 0.25

argv = sys.argv[1:]
SAL = None
if "--salida" in argv:
    i = argv.index("--salida")
    if i + 1 >= len(argv):
        sys.exit("falta la carpeta después de --salida")
    SAL = Path(argv[i + 1]).resolve()
    del argv[i:i + 2]
if not argv:
    sys.exit(__doc__)
G = Path(argv[0]).resolve()
SAL = SAL or G.parent
SAL.mkdir(parents=True, exist_ok=True)
g = json.load(open(G, encoding="utf-8"))


def cuadro(f):
    img = Image.open(G.parent / f["imagen"]).convert("RGB")
    for x, y, w, h in g.get("blur", []) + f.get("blur", []):
        caja = tuple(int(round(v)) for v in (x, y, x + w, y + h))
        img.paste(img.crop(caja).filter(ImageFilter.GaussianBlur(16)), caja[:2])
    iw, ih = img.size
    if iw / ih >= 16 / 9:                                   # más ancha que 16:9: recorte a lo ancho
        ancho = round(ih * 16 / 9)
        x0 = min(max(0, g.get("recorte_x", (iw - ancho) // 2)), iw - ancho)
        img, s = img.crop((x0, 0, x0 + ancho, ih)), W / ancho
    else:                                                   # más alta: se toma desde arriba
        alto = round(iw * 9 / 16)
        x0, img, s = 0, img.crop((0, 0, iw, alto)), W / iw
    return img.resize((W, H), Image.LANCZOS), x0, s


fotos = [cuadro(f) for f in g["fotos"]]
x0, s = fotos[0][1], fotos[0][2]
n = int(round(g["duracion"] * FPS))
cortes = [f.get("hasta", g["duracion"]) for f in g["fotos"]]
mp4 = SAL / f"{g['clip']}.mp4"
enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                        "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "14", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart", str(mp4)], stdin=subprocess.PIPE)
for k in range(n):
    t = k / FPS
    i = next((j for j, c in enumerate(cortes) if t < c), len(fotos) - 1)
    img = fotos[i][0]
    if i > 0 and t < cortes[i - 1] + FUNDIDO:               # fundido desde la captura anterior
        img = Image.blend(fotos[i - 1][0], img, (t - cortes[i - 1]) / FUNDIDO)
    enc.stdin.write(img.tobytes())
enc.stdin.close()
if enc.wait() != 0:
    sys.exit(f"ffmpeg falló al escribir {mp4}")

cajas = {nombre: [round((x - x0) * s), round(y * s), round(w * s), round(h * s)]
         for nombre, (x, y, w, h) in g.get("cajas", {}).items()}
json.dump({"cajas": cajas, "blur": []}, open(SAL / f"{g['clip']}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("LISTO", mp4, len(fotos), "capturas", list(cajas))
