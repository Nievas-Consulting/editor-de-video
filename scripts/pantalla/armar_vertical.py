"""Arma un vertical 1080x1920 con una grabación de pantalla arriba, subtítulos en el medio y la
cámara abajo (el molde de franjas). La pantalla lleva una cámara virtual que viaja de una región a
otra en la palabra que la nombra y se acerca despacio mientras el plano está quieto.

    0-318      negro (para el título, si lo pones en la app de edición o en la publicación)
    318-944    la pantalla, recortada con precisión de fracción de píxel
    944-1087   negro con los subtítulos
    1087-1725  la cámara, recortada y con esquinas redondeadas
    1725-1920  negro

Las alturas, las regiones de la página y los planos van en un JSON (ver vertical.ejemplo.json).
La grabación de pantalla sale de grabar_web.mjs (pantalla entera a escala fija: el recorte se hace
aquí; recortar en el navegador hace temblar la imagen).

Cada plano es [cuándo, región]. "Cuándo" es un segundo o una frase: con --palabras (una
transcripción [{text, start, end}]) la frase se busca hacia adelante desde el plano anterior y el
movimiento arranca en su primera palabra. Así nada queda escrito a mano en segundos.

Uso:
    python scripts/pantalla/armar_vertical.py --config vertical.json --cuadros work/pantalla/c \
        --camara crudo.mp4 --palabras words.json --salida output/vertical.mp4
    python scripts/pantalla/armar_vertical.py ... --fotos 1,5,12      (solo capturas, sin render)
    python scripts/pantalla/armar_vertical.py ... --velocidad 1.04    (otra versión: audio con
                                                                       atempo, sin cambiar el tono)
Sin --camara la franja de abajo queda negra (sirve para probar la pantalla sola); el audio sale de
--camara o de --audio, y si no hay ninguno el video va mudo y dura --duracion segundos.
"""
import argparse
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "scripts"))
import reel_subtitulos as S  # noqa: E402  (cues y ass_tiempo, compartidos con las recetas)

FPS = 30
ANCHO, ALTO = 1080, 1920
FUENTE_DEF = RAIZ / "composicion" / "assets" / "fonts" / "BricolageGrotesque.ttf"


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z0-9 ]", "", "".join(c for c in s if unicodedata.category(c) != "Mn"))


def suave(p):
    p = max(0.0, min(1.0, p))
    return p * p * (3 - 2 * p)


class Armado:
    def __init__(self, cfg, palabras):
        self.c = cfg
        f = cfg.get("franjas", {})
        self.y_pant, self.h_pant = f.get("pantalla", [318, 626])
        self.y_sub, self.h_sub = f.get("subtitulos", [944, 143])
        self.y_cam, self.h_cam = f.get("camara", [1087, 638])
        self.pag_w, self.pag_h = cfg.get("pagina", [1920, 1080])
        self.aspecto = ANCHO / self.h_pant
        self.trans = cfg.get("transicion", 0.6)
        self.deriva_max = cfg.get("deriva", 0.025)
        self.R = cfg["regiones"]
        self.planos = self.resolver(cfg["planos"], palabras)

    def resolver(self, planos, palabras):
        tok = [norm(w["text"]) for w in palabras]
        cursor, out = 0, []
        for cuando, region in planos:
            if region not in self.R:
                sys.exit(f"plano con una región que no existe: {region}")
            if isinstance(cuando, (int, float)):
                out.append((float(cuando), region))
                continue
            q = norm(cuando).split()
            for i in range(cursor, len(tok) - len(q) + 1):
                if tok[i:i + len(q)] == q:
                    cursor = i + 1
                    out.append((float(palabras[i]["start"]), region))
                    break
            else:
                sys.exit(f"no encontré la frase {cuando!r} en las palabras (desde la palabra {cursor})")
        return sorted(out)

    def caja(self, nombre):
        x, y, w = self.R[nombre]
        return (x, y, w, w / self.aspecto)

    def deriva(self, c, quieto):
        x, y, w, h = c
        f = 1 - self.deriva_max * min(1.0, max(0.0, quieto - self.trans) / 4.0)
        return (x + (w - w * f) / 2, y + (h - h * f) / 2, w * f, h * f)

    def region_en(self, t):
        idx = 0
        for i, (t0, _) in enumerate(self.planos):
            if t >= t0:
                idx = i
        t0, nom = self.planos[idx]
        dest = self.caja(nom)
        origen = dest if idx == 0 else self.deriva(self.caja(self.planos[idx - 1][1]), t0 - self.planos[idx - 1][0])
        p = (t - t0) / self.trans
        if p < 1 and origen != dest:
            k = suave(p)
            return tuple(o + (d - o) * k for o, d in zip(origen, dest))
        return self.deriva(dest, t - t0)

    def banda(self, cuadros, prefijo, ext, escala, n, t):
        i = max(0, min(int(round(t * FPS)), n - 1))
        im = Image.open(cuadros / f"{prefijo}{i:05d}.{ext}")
        x, y, w, h = self.region_en(t)
        # una región más ancha o más alta que la página se achica sobre su centro
        k = min(1.0, self.pag_w / w, self.pag_h / h)
        if k < 1:
            x, y, w, h = x + w * (1 - k) / 2, y + h * (1 - k) / 2, w * k, h * k
        x = max(0, min(x, self.pag_w - w))
        y = max(0, min(y, self.pag_h - h))
        b = tuple(v * escala for v in (x, y, x + w, y + h))
        return im.resize((ANCHO, self.h_pant), Image.LANCZOS, box=b).convert("RGB")

    def ass(self, palabras, ruta, fuente_nombre, tamano, velocidad):
        S.CORRECCIONES = self.c.get("correcciones", {})
        cs = S.cues(palabras)
        lineas = [
            "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {ANCHO}", f"PlayResY: {ALTO}", "",
            "[V4+ Styles]",
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
            "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
            "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
            f"Style: Sub,{fuente_nombre},{tamano},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,"
            "-1,0,0,0,100,100,2,0,1,0,0,5,40,40,0,1",
            "", "[Events]",
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
        ]
        for i, c in enumerate(cs):
            ini = c[0]["s"]
            fin = cs[i + 1][0]["s"] if i + 1 < len(cs) else c[-1]["e"] + 0.4
            fin = min(fin, c[-1]["e"] + 0.8)
            lineas.append(f"Dialogue: 0,{S.ass_tiempo(ini / velocidad)},{S.ass_tiempo(fin / velocidad)},Sub,,0,0,0,,"
                          f"{{\\pos({ANCHO // 2},{self.y_sub + self.h_sub // 2})}}{' '.join(p['t'] for p in c)}")
        Path(ruta).write_text("\n".join(lineas) + "\n", encoding="utf-8")
        return cs


def duracion(v):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", str(v)]).decode().strip())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--cuadros", required=True, help="carpeta de grabar_web.mjs")
    ap.add_argument("--prefijo", default="c")
    ap.add_argument("--escala", type=float, default=2, help="el --dpr con que se grabó")
    ap.add_argument("--camara", help="video de la cámara (también da el audio)")
    ap.add_argument("--audio", help="audio aparte, si no hay cámara o si la voz se grabó sola")
    ap.add_argument("--palabras", help="transcripción [{text,start,end}] para subtítulos y planos por frase")
    ap.add_argument("--duracion", type=float, help="segundos, si no hay cámara ni audio")
    ap.add_argument("--velocidad", type=float, default=1.0)
    ap.add_argument("--fuente", default=str(FUENTE_DEF), help="TTF/OTF de los subtítulos")
    ap.add_argument("--tamano", type=int, default=66)
    ap.add_argument("--salida", default="vertical.mp4")
    ap.add_argument("--fotos", help="segundos del video final separados por coma: solo capturas")
    a = ap.parse_args()

    cfg = json.loads(Path(a.config).read_text(encoding="utf-8"))
    palabras = json.loads(Path(a.palabras).read_text(encoding="utf-8")) if a.palabras else []
    if isinstance(palabras, dict):
        palabras = palabras.get("words", [])
    A = Armado(cfg, palabras)
    cuadros = Path(a.cuadros)
    archivos = sorted(cuadros.glob(f"{a.prefijo}[0-9]*.*"))
    if not archivos:
        sys.exit(f"no hay cuadros {a.prefijo}*.jpg en {cuadros}")
    ext, n_cuadros = archivos[0].suffix[1:], len(archivos)
    fuente = ImageFont.truetype(a.fuente, a.tamano)
    nombre_fuente = fuente.getname()[0]
    fuente_dir = Path(a.fuente).resolve().parent.as_posix().replace(":", "\\:")

    base = a.camara or a.audio
    dur = duracion(base) if base else (a.duracion or n_cuadros / FPS)
    vel = a.velocidad
    salida = Path(a.salida).resolve()
    salida.parent.mkdir(parents=True, exist_ok=True)
    trabajo = salida.parent / f"_{salida.stem}"
    trabajo.mkdir(exist_ok=True)

    subs = trabajo / "subs.ass"
    cs = A.ass(palabras, subs, nombre_fuente, a.tamano, vel) if palabras else []
    if cs:
        ancho, largo = max((fuente.getlength(" ".join(p["t"] for p in c)), " ".join(p["t"] for p in c)) for c in cs)
        if ancho > ANCHO - 80:
            sys.exit(f"un subtítulo no entra en el ancho ({ancho:.0f} px: {largo}): baja --tamano")
    rx = cfg.get("radio", 34)
    masc = trabajo / "mascara.png"
    m = Image.new("L", (ANCHO, A.h_cam), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, ANCHO - 1, A.h_cam - 1), radius=rx, fill=255)
    m.save(masc)
    print(f"{dur:.2f} s · velocidad {vel} -> {dur / vel:.2f} s · {n_cuadros} cuadros de pantalla · "
          f"{len(A.planos)} planos · {len(cs)} subtítulos")

    if a.camara:
        cx, cy, cw, ch = cfg.get("cam_recorte", [0, 0, 1920, 1080])
        cam = (f"[0:v]{f'setpts=PTS/{vel},fps={FPS},' if vel != 1 else ''}crop={cw}:{ch}:{cx}:{cy},"
               f"scale={ANCHO}:{A.h_cam}:flags=lanczos,format=rgba[cam];"
               f"[2:v]format=gray,scale={ANCHO}:{A.h_cam}[m];[cam][m]alphamerge[camm];")
        pegar_cam = f"[t1][camm]overlay=0:{A.y_cam}[t2];"
    else:
        cam, pegar_cam = "", "[t1]null[t2];"
    sub_fil = f"subtitles={subs.name}:fontsdir='{fuente_dir}'" if cs else "null"

    if a.fotos:
        for s in [float(v) for v in a.fotos.split(",")]:
            A.banda(cuadros, a.prefijo, ext, a.escala, n_cuadros, s * vel).save(trabajo / "_banda.png")
            ent = (["-ss", str(s * vel), "-i", str(a.camara)] if a.camara else ["-f", "lavfi", "-i", "color=black:s=16x16"])
            fil = (f"color=black:{ANCHO}x{ALTO}:d=1[bg];{cam}[bg][1:v]overlay=0:{A.y_pant}[t1];{pegar_cam}"
                   f"[t2]setpts={s}/TB,{sub_fil}[v]")
            out = trabajo / f"foto_{s:05.2f}.png"
            subprocess.run(["ffmpeg", "-v", "error", "-y", *ent, "-i", "_banda.png", "-i", "mascara.png",
                            "-filter_complex", fil, "-map", "[v]", "-frames:v", "1", out.name],
                           check=True, cwd=trabajo)
            print("->", out)
        return

    # 1) la franja de pantalla, cuadro por cuadro, muestreada en el tiempo de antes de la velocidad
    banda = trabajo / "_banda.mp4"
    n = int(round(dur / vel * FPS))
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{ANCHO}x{A.h_pant}", "-r", str(FPS), "-i", "-", "-c:v", "libx264",
                            "-preset", "medium", "-crf", "14", "-pix_fmt", "yuv420p", str(banda)],
                           stdin=subprocess.PIPE)
    for i in range(n):
        enc.stdin.write(A.banda(cuadros, a.prefijo, ext, a.escala, n_cuadros, i / FPS * vel).tobytes())
        if i % 300 == 0:
            print(f"  pantalla {i}/{n}")
    enc.stdin.close()
    enc.wait()

    # 2) el armado
    if a.camara:
        ent0 = ["-i", str(Path(a.camara).resolve())]
    else:
        ent0 = ["-f", "lavfi", "-i", "color=black:s=16x16"]
    audio_ent = a.camara or a.audio
    entradas = [*ent0, "-i", banda.name, "-loop", "1", "-i", masc.name]
    mapa_audio = []
    fil_audio = ""
    if audio_ent:
        if a.audio:
            entradas += ["-i", str(Path(a.audio).resolve())]
            idx = 3
        else:
            idx = 0
        fil_audio = f";[{idx}:a]{f'atempo={vel}' if vel != 1 else 'anull'}[a]"
        mapa_audio = ["-map", "[a]", "-c:a", "aac", "-b:a", "192k"]
    fil = (f"color=black:{ANCHO}x{ALTO}:r={FPS}:d={dur / vel:.3f}[bg];{cam}"
           f"[bg][1:v]overlay=0:{A.y_pant}:shortest=1[t1];{pegar_cam}[t2]{sub_fil}[v]{fil_audio}")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *entradas, "-filter_complex", fil, "-map", "[v]",
                    *mapa_audio, "-frames:v", str(n), "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                    "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(salida)], check=True, cwd=trabajo)
    print("->", salida)


if __name__ == "__main__":
    main()
