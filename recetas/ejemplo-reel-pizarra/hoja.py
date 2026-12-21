"""Hoja de contactos de fotos/: python hoja.py salida.jpg patron [columnas] [ancho_celda]
Ejemplo: python hoja.py fotos/_hoja.jpg "spec_cuerpo_t_*" 5 400"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sal, pat = sys.argv[1], sys.argv[2]
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 4
cw = int(sys.argv[4]) if len(sys.argv) > 4 else 480
fs = sorted(Path(__file__).parent.joinpath("fotos").glob(pat))
ims = [Image.open(f).convert("RGB") for f in fs]
ch = max(int(im.height * cw / im.width) for im in ims)
filas = (len(ims) + cols - 1) // cols
hoja = Image.new("RGB", (cols * cw, filas * (ch + 22)), (40, 40, 40))
d = ImageDraw.Draw(hoja)
for i, (f, im) in enumerate(zip(fs, ims)):
    x, y = (i % cols) * cw, (i // cols) * (ch + 22)
    hoja.paste(im.resize((cw, int(im.height * cw / im.width))), (x, y + 22))
    d.text((x + 4, y + 4), f.stem[-22:], fill=(255, 255, 0))
hoja.save(sal, quality=88)
print(sal, len(ims), "fotos")
