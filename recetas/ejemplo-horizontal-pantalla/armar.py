"""Arma el video horizontal (1920x1080, 30 fps): la persona a cámara y una página grabada.

Dos modos de plano, cada uno anclado a la frase que lo abre (planos.json):

    cara     la cámara a pantalla completa (el gancho y el cierre)
    partida  sobre un fondo claro: la cámara a la izquierda (x 48, y 120, 592x840, recorte fijo y
             esquinas redondeadas) y la página a la derecha (x 672, y 120, 1200x840), con una cámara
             virtual que viaja de una región a otra en su palabra y se acerca despacio mientras
             el plano está quieto

El cambio de modo es un corte seco. La página sale de grabar.py (cuadros/, pantalla entera a
escala fija): el recorte se hace aquí con precisión de fracción de píxel, así no tiembla. La voz se
lleva a -16 LUFS con un limitador; sin subtítulos ni música (si los quieres, la música se suma
después con scripts/mezclar_cama.py).

Uso (desde esta carpeta):
    python armar.py                  -> output/ejemplo-horizontal-pantalla/horizontal.mp4 (raíz del repo)
    python armar.py --fotos 1,8,15   -> fotos/h_<t>.png, sin render
"""
import argparse
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw

AQUI = Path(__file__).parent
RAIZ = AQUI.parents[1]
SALIDA = RAIZ / "output" / "ejemplo-horizontal-pantalla"
CAMARA = Path(os.environ.get("RECETA_CAMARA", AQUI / "crudo" / "camara.mp4"))
FPS = 30
ANCHO, ALTO = 1920, 1080
ESCALA = 2                        # el --dpr de la grabación
PAG_W, PAG_H = 1920, 1080         # la página en px CSS
TRANS, DERIVA = 0.6, 0.025
VOZ_LUFS = -16.0

CFG = json.load(open(AQUI / "planos.json", encoding="utf-8"))
VENT = CFG["ventana"]
PX, PY, PW, PH = VENT["pantalla"]
CX, CY, CW, CH = VENT["camara"]
ASPECTO = PW / PH


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z0-9 ]", "", "".join(c for c in s if unicodedata.category(c) != "Mn"))


def suave(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


def planos():
    pal = json.load(open(AQUI / "words.json", encoding="utf-8"))
    tok = [norm(w["text"]) for w in pal]
    out, cursor = [], 0
    for frase, modo, region in CFG["planos"]:
        q = norm(frase).split()
        for i in range(cursor, len(tok) - len(q) + 1):
            if tok[i:i + len(q)] == q:
                cursor = i + 1
                # el plano cambia un poco antes de la palabra, en el aire entre las dos
                t = 0.0 if i == 0 else max(pal[i - 1]["end"], pal[i]["start"] - 0.15)
                out.append((round(t, 3), modo, region))
                break
        else:
            sys.exit(f"no encontré la frase {frase!r} en words.json")
    return out


PLANOS = planos()


def caja(nombre):
    x, y, w = CFG["regiones"][nombre]
    return (x, y, w, w / ASPECTO)


def deriva(c, quieto):
    x, y, w, h = c
    f = 1 - DERIVA * min(1.0, max(0.0, quieto - TRANS) / 4.0)
    return (x + (w - w * f) / 2, y + (h - h * f) / 2, w * f, h * f)


def region_en(t):
    """el encuadre de la página en el segundo t (solo planos partidos; entre dos partidos viaja)"""
    part = [(t0, r) for t0, m, r in PLANOS if m == "partida"]
    idx = max([i for i, (t0, _) in enumerate(part) if t >= t0] or [0])
    t0, nom = part[idx]
    dest = caja(nom)
    previo = [p for p in PLANOS if p[0] < t0]
    seguido = idx > 0 and previo and previo[-1][1] == "partida"
    origen = deriva(caja(part[idx - 1][1]), t0 - part[idx - 1][0]) if seguido else dest
    p = (t - t0) / TRANS
    if p < 1 and origen != dest:
        k = suave(p)
        return tuple(o + (d - o) * k for o, d in zip(origen, dest))
    return deriva(dest, t - t0)


def modo_en(t):
    m = PLANOS[0][1]
    for t0, mo, _ in PLANOS:
        if t >= t0:
            m = mo
    return m


def ventana_pagina(t, n_cuadros):
    i = max(0, min(int(round(t * FPS)), n_cuadros - 1))
    im = Image.open(AQUI / "cuadros" / f"c{i:05d}.jpg")
    x, y, w, h = region_en(t)
    k = min(1.0, PAG_W / w, PAG_H / h)
    if k < 1:
        x, y, w, h = x + w * (1 - k) / 2, y + h * (1 - k) / 2, w * k, h * k
    x = max(0, min(x, PAG_W - w))
    y = max(0, min(y, PAG_H - h))
    return im.resize((PW, PH), Image.LANCZOS, box=tuple(v * ESCALA for v in (x, y, x + w, y + h))).convert("RGB")


def mascara(w, h, ruta):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius=VENT["radio"], fill=255)
    m.save(ruta)


def duracion(v):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", str(v)]).decode())


def lufs(args):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *args, "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True)
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)[-1])


def intervalos_partida(dur):
    out = []
    for i, (t0, m, _) in enumerate(PLANOS):
        if m == "partida":
            t1 = PLANOS[i + 1][0] if i + 1 < len(PLANOS) else dur
            out.append((t0, t1))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fotos", default=None)
    a = ap.parse_args()
    n_cuadros = len(list((AQUI / "cuadros").glob("c*.jpg")))
    if not n_cuadros:
        sys.exit("no hay cuadros: corre python grabar.py")
    dur = duracion(CAMARA)
    mascara(CW, CH, AQUI / "_mascara_cam.png")
    mascara(PW, PH, AQUI / "_mascara_pag.png")
    rx, ry, rw, rh = CFG["cam_recorte_partida"]
    fondo = VENT["fondo"].lstrip("#")
    print(f"{dur:.2f} s · {n_cuadros} cuadros de página · planos: " +
          " · ".join(f"{t:.2f} {m}{'/' + r if r else ''}" for t, m, r in PLANOS))

    def filtro(cuando):
        return (f"[0:v]scale={ANCHO}:{ALTO},split[full][c];"
                f"[c]crop={rw}:{rh}:{rx}:{ry},scale={CW}:{CH}:flags=lanczos,format=rgba[cr];"
                f"[3:v]format=gray[mc];[cr][mc]alphamerge[cam];"
                f"[1:v]format=rgba[pg];[4:v]format=gray[mp];[pg][mp]alphamerge[pag];"
                f"color=0x{fondo}:{ANCHO}x{ALTO}:r={FPS}[bg];"
                f"[bg][cam]overlay={CX}:{CY}:shortest=1[b1];[b1][pag]overlay={PX}:{PY}[part];"
                f"[full][part]overlay=0:0:enable='{cuando}'[v]")

    if a.fotos:
        (AQUI / "fotos").mkdir(exist_ok=True)
        for s in [float(x) for x in a.fotos.split(",")]:
            ventana_pagina(s, n_cuadros).save(AQUI / "_pagina.png")
            cuando = "1" if modo_en(s) == "partida" else "0"
            out = AQUI / "fotos" / f"h_{s:05.2f}.png"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(s), "-i", str(CAMARA),
                            "-loop", "1", "-i", "_pagina.png", "-f", "lavfi", "-i", "anullsrc",
                            "-loop", "1", "-i", "_mascara_cam.png", "-loop", "1", "-i", "_mascara_pag.png",
                            "-filter_complex", filtro(cuando), "-map", "[v]", "-frames:v", "1", str(out)],
                           check=True, cwd=AQUI)
            print("->", out.name, modo_en(s))
        return

    # 1) la ventana de la página, cuadro por cuadro (en los planos a cara va un cuadro gris: no se ve)
    n = int(round(dur * FPS))
    pagina = AQUI / "_pagina.mp4"
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{PW}x{PH}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                            "-crf", "14", "-pix_fmt", "yuv420p", str(pagina)], stdin=subprocess.PIPE)
    gris = Image.new("RGB", (PW, PH), (128, 128, 128)).tobytes()
    for i in range(n):
        t = i / FPS
        enc.stdin.write(ventana_pagina(t, n_cuadros).tobytes() if modo_en(t) == "partida" else gris)
        if i % 300 == 0:
            print(f"  página {i}/{n}")
    enc.stdin.close()
    enc.wait()

    # 2) la voz a -16 LUFS con un limitador (se mide lo que sale y se corrige: el limitador come algo)
    voz = AQUI / "_voz.wav"
    g = VOZ_LUFS - lufs(["-i", str(CAMARA), "-map", "0:a"])
    for _ in range(3):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(CAMARA), "-af",
                        f"volume={g:.2f}dB,alimiter=limit=0.71:attack=5:release=50:level=false",
                        "-ar", "48000", "-ac", "2", str(voz)], check=True)
        sale = lufs(["-i", str(voz)])
        if abs(sale - VOZ_LUFS) < 0.3:
            break
        g += VOZ_LUFS - sale

    # 3) el armado
    cuando = "+".join(f"between(t,{a0:.3f},{b0 - 0.001:.3f})" for a0, b0 in intervalos_partida(dur)) or "0"
    SALIDA.mkdir(parents=True, exist_ok=True)
    salida = SALIDA / "horizontal.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(CAMARA), "-i", pagina.name, "-i", voz.name,
                    "-loop", "1", "-i", "_mascara_cam.png", "-loop", "1", "-i", "_mascara_pag.png",
                    "-filter_complex", filtro(cuando), "-map", "[v]", "-map", "2:a", "-frames:v", str(n),
                    "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(salida)], check=True, cwd=AQUI)
    print(f"-> {salida} · voz {sale:.1f} LUFS")


if __name__ == "__main__":
    main()
