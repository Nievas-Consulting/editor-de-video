"""Plano S: la pantalla de una herramienta a cuadro completo y tu cara en un cuadrado abajo a la izquierda.

Es el plano para cuando hablas de una herramienta y se tiene que ver la herramienta real: la pantalla
manda, y tu cara sigue presente en un cuadrado de 420x420 (a 40 px de los bordes, esquinas redondeadas,
borde blanco fino y sombra suave). El recorte de la cara es fijo: cámara fija, sin zoom ni movimiento.

  python scripts/pantalla/plano_s.py --pantalla work/pantalla/capturas/panel.mp4 \\
         --camara work/tramo.mp4 --salida output/plano-s.mp4 \\
         [--cajas work/pantalla/capturas/panel.json] [--recuadros recuadros.json] \\
         [--cara X,Y,LADO] [--blur X,Y,W,H ...]

- --pantalla: el clip de la herramienta (capturar_web.cjs, armar_fotos.py o grabar_escritorio.py).
  Se lleva a 1920x1080 sin deformar. Si es más corto que la cámara, queda quieto en su último cuadro;
  si es más largo, se recorta.
- --camara: el tramo de cámara ya cortado. Manda la duración y el audio sale de aquí.
- --cara: el cuadrado que se recorta de la cámara, en píxeles de la cámara (esquina de arriba a la
  izquierda y lado). Se mide mirando un cuadro (contact_sheet.py): la cara centrada a lo ancho y apenas
  arriba del medio, con los hombros. Sin --cara se toma un cuadrado centrado a lo ancho, de 60% del alto.
- --cajas: el JSON que deja capturar_web.cjs ({"cajas": {nombre: [x, y, w, h]}, "blur": [...]}).
- --recuadros: qué cajas se resaltan y cuándo, en segundos del plano:
  [{"nombre": "pedidos", "ini": 1.2, "dur": 2.5}]. Entran con un fundido corto, en el color de --color.
- --blur: rectángulos de la pantalla que se desenfocan (nombres, teléfonos, montos). Se suman a los del
  JSON de las cajas.

Solo usa ffmpeg, numpy y Pillow. No llama a ninguna API paga.
"""
import argparse
import json
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H, FPS = 1920, 1080, 30
LADO, MARGEN, RADIO, BORDE = 420, 40, 28, 3
FUNDIDO = 0.2


def duracion(ruta):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", ruta],
                         capture_output=True, text=True).stdout.strip()
    return float(out)


def medidas(ruta):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "csv=p=0", ruta], capture_output=True, text=True).stdout.strip()
    w, h = out.split(",")[:2]
    return int(w), int(h)


def lector(cmd, tam):
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    while True:
        b = p.stdout.read(tam)
        if len(b) < tam:
            return
        yield b


def mascara_redonda(w, h, r):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], r, fill=255)
    return np.asarray(m, np.float32)[..., None] / 255.0


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--pantalla", required=True)
    a.add_argument("--camara", required=True)
    a.add_argument("--salida", required=True)
    a.add_argument("--cajas")
    a.add_argument("--recuadros")
    a.add_argument("--cara")
    a.add_argument("--blur", nargs="*", default=[])
    a.add_argument("--color", default="#1AA05F", help="color de los recuadros (hex)")
    args = a.parse_args()

    dur = duracion(args.camara)
    n = int(round(dur * FPS))
    cw, ch = medidas(args.camara)
    if args.cara:
        cx, cy, cl = (int(v) for v in args.cara.split(","))
    else:
        cl = min(cw, int(ch * 0.6))                 # también con una cámara vertical
        cx, cy = (cw - cl) // 2, max(0, int(ch * 0.4) - cl // 2)
    if cx < 0 or cy < 0 or cx + cl > cw or cy + cl > ch:
        sys.exit(f"--cara {cx},{cy},{cl} se sale de la cámara ({cw}x{ch})")

    datos = json.load(open(args.cajas, encoding="utf-8")) if args.cajas else {"cajas": {}, "blur": []}
    blur = [list(map(float, b)) for b in datos.get("blur", [])] + [list(map(float, b.split(","))) for b in args.blur]
    recuadros = json.load(open(args.recuadros, encoding="utf-8")) if args.recuadros else []
    for r in recuadros:
        if r["nombre"] not in datos.get("cajas", {}):
            sys.exit(f"el recuadro '{r['nombre']}' no está en las cajas de {args.cajas}")

    color = tuple(int(args.color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    capas = []                                   # un recuadro pintado por caja: (rgba como float, ini, fin)
    for r in recuadros:
        x, y, w, h = datos["cajas"][r["nombre"]]
        im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(im).rounded_rectangle([x - 6, y - 6, x + w + 6, y + h + 6], 10, outline=color + (255,), width=BORDE + 1)
        capas.append((np.asarray(im, np.float32) / 255.0, r["ini"], r["ini"] + r.get("dur", 2.5)))

    # el cuadrado de la cara: máscara redondeada, anillo blanco y sombra, todo calculado una vez
    m = mascara_redonda(LADO, LADO, RADIO)
    m_in = np.zeros_like(m)
    m_in[BORDE:-BORDE, BORDE:-BORDE] = mascara_redonda(LADO - 2 * BORDE, LADO - 2 * BORDE, RADIO - BORDE)
    anillo = m - m_in
    X0, Y0 = MARGEN, H - MARGEN - LADO
    sombra = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sombra).rounded_rectangle([X0, Y0 + 10, X0 + LADO, Y0 + LADO + 10], RADIO, fill=255)
    sombra = np.asarray(sombra.filter(ImageFilter.GaussianBlur(18)), np.float32)[..., None] / 255.0 * 0.22

    pant = lector(["ffmpeg", "-v", "error", "-i", args.pantalla, "-vf",
                   f"fps={FPS},scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:white,"
                   f"tpad=stop_mode=clone:stop_duration={dur + 1:.2f}", "-t", f"{dur:.3f}",
                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], W * H * 3)
    cam = lector(["ffmpeg", "-v", "error", "-i", args.camara, "-vf",
                  f"fps={FPS},crop={cl}:{cl}:{cx}:{cy},scale={LADO}:{LADO}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                 LADO * LADO * 3)
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-i", args.camara, "-map", "0:v", "-map", "1:a?", "-c:v", "libx264",
                            "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                            "-shortest", "-movflags", "+faststart", args.salida], stdin=subprocess.PIPE)
    ultimo = None
    for k in range(n):
        t = k / FPS
        b = next(pant, None)
        if b is not None:
            ultimo = b
        if ultimo is None:
            sys.exit("no se pudo leer la pantalla")
        f = np.frombuffer(ultimo, np.uint8).reshape(H, W, 3).astype(np.float32)
        if blur:
            img = Image.fromarray(f.astype(np.uint8))
            for x, y, w, h in blur:
                caja = (int(x), int(y), int(x + w), int(y + h))
                img.paste(img.crop(caja).filter(ImageFilter.GaussianBlur(16)), caja[:2])
            f = np.asarray(img, np.float32)
        for rgba, ini, fin in capas:
            if ini <= t < fin:
                alfa = min(1.0, (t - ini) / FUNDIDO, (fin - t) / FUNDIDO) * rgba[..., 3:]
                f = f * (1 - alfa) + rgba[..., :3] * 255 * alfa
        f *= 1 - sombra
        c = next(cam, None)
        if c is not None:
            cara = np.frombuffer(c, np.uint8).reshape(LADO, LADO, 3).astype(np.float32)
            reg = f[Y0:Y0 + LADO, X0:X0 + LADO]
            reg[:] = reg * (1 - m) + cara * m_in + 255 * anillo
        enc.stdin.write(f.clip(0, 255).astype(np.uint8).tobytes())
    enc.stdin.close()
    if enc.wait() != 0:
        sys.exit(f"ffmpeg falló al escribir {args.salida}")
    print(f"LISTO {args.salida}: {dur:.2f} s, {len(capas)} recuadros, {len(blur)} zonas difuminadas")


if __name__ == "__main__":
    main()
