"""Arma las versiones del reel de ejemplo: 1080x1920, partido de principio a fin.

    0-944     el pizarrón (pizarra.html, grabado por grabar_todo.py)
    944-1087  negro con los subtítulos (sin caja)
    1087-1920 la persona que habla, recortada, con las esquinas de arriba redondeadas

Los cuadros del pizarrón ya salen grabados a 1080x944 (cuadros/spec_hookN y cuadros/spec_cuerpo):
aquí se empaquetan (_banda_hookN.mp4, _banda_cuerpo.mp4) y cada versión toma lo suyo. La voz va a
-14 LUFS con un limitador, sin música (si quieres música, súmala después con
scripts/mezclar_cama.py). Cada versión con su gancho, su tamaño de subtítulo y su velocidad.

Uso (desde esta carpeta):
    python armar.py                     (todas las versiones de linea.py)
    python armar.py 2                   (algunas)
    python armar.py --fotos 1:3,20,45   (capturas de la versión 1 en esos segundos, sin render)
    python armar.py --usar-banda ...    (reusa las franjas ya empaquetadas)
Sale: output/ejemplo-reel-pizarra/pizarra_v<k>_<gancho>.mp4 en la raíz del repo.
"""
import argparse
import io
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import reel_subtitulos as S                  # noqa: E402  (cues/ass_tiempo)
import linea as L                            # noqa: E402

AQUI = Path(__file__).parent
RAIZ = AQUI.parents[1]
SALIDA = RAIZ / "output" / "ejemplo-reel-pizarra"
FUENTES = RAIZ / "composicion" / "assets" / "fonts"
FPS = 30
ANCHO, ALTO = 1080, 1920
Y_PANT, H_PANT = 0, 944
Y_SUB, H_SUB = 944, 143
Y_CAM, H_CAM = 1087, 833
# Se recorta al aspecto de la franja de cámara (1400/1080 = 1,2965 = 1080/833). Mueve la x para que
# la cara quede centrada en tu grabación (aquí, un recorte centrado de un corte 1920x1080).
CAM_CROP = (260, 0, 1400, 1080)      # x, y, w, h sobre el corte 1920x1080
RADIO = 34
VOZ_LUFS = -14.0                     # voz sola, sin música
SUFIJO = ""
# libass lee la ruta de las tipografías dentro del filtro: los dos puntos de "C:" van escapados
FUENTES_FF = FUENTES.as_posix().replace(":", "\\:")

# se corrige el cartel, nunca el audio: palabra en mayúsculas sin puntuación -> cómo se escribe
CORRECCIONES = {"2": "DOS"}
# palabras que el transcriptor parte o escucha mal: (lo que escribió, lo que se dijo). Ejemplo:
# (["Tu", "negocio", "punto"], ["Tunegocio.com"])
REEMPLAZOS = []


def reemplazar(palabras):
    out, i = [], 0
    while i < len(palabras):
        for viejo, nuevo in REEMPLAZOS:
            n = len(viejo)
            if [w["text"].strip(".,") for w in palabras[i:i + n]] == viejo:
                a, z = palabras[i]["start"], palabras[i + n - 1]["end"]
                paso = (z - a) / len(nuevo)
                out += [dict(palabras[i], text=t, start=a + k * paso, end=a + (k + 1) * paso)
                        for k, t in enumerate(nuevo)]
                i += n
                break
        else:
            out.append(palabras[i])
            i += 1
    return out


def empaquetar(nombre, salida):
    """Los cuadros del tablero (jpg) a un video, sin tocarlos."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i",
                    str(AQUI / "cuadros" / nombre / "f_%05d.jpg"), "-c:v", "libx264", "-preset", "medium",
                    "-crf", "14", "-pix_fmt", "yuv420p", str(salida)], check=True)


# ------------------------------------------------------------------ tiempos de cada version
def mapa_version(k):
    """Las piezas de la version k en el tiempo final ANTES de la velocidad: lista de
    (parte, desde_cuadro, hasta_cuadro)."""
    v = L.VERSIONES[k]
    return [(v["hook"], 0, L.CUADROS[v["hook"]])] + [("cuerpo", a, b) for a, b in v["cuerpo"]]


def palabras_version(k):
    out, t = [], 0.0
    pal = {p: reemplazar(w) for p, w in L.PAL.items()}
    for parte, a, b in mapa_version(k):
        for w in pal[parte]:
            if a / FPS - 0.02 <= w["start"] < b / FPS - 0.02:
                out.append(dict(w, start=w["start"] - a / FPS + t, end=min(w["end"], b / FPS) - a / FPS + t))
        t += (b - a) / FPS
    vel = L.VERSIONES[k]["vel"]
    return [dict(w, start=w["start"] / vel, end=w["end"] / vel) for w in out], t / vel


# ------------------------------------------------------------------ subtitulos
def escribir_ass(k, palabras, ruta):
    v = L.VERSIONES[k]
    S.CORRECCIONES = CORRECCIONES
    cs = S.cues(palabras, tope_union=22)          # carteles cortos que entran en el ancho
    cab = ("Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
           "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
           "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding")
    negrita = -1
    lineas = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {ANCHO}", f"PlayResY: {ALTO}", "",
        "[V4+ Styles]", cab,
        f"Style: Sub,{v['fuente']},{v['tamano']},&H00FFFFFF,&H00FFFFFF,&H00000000,"
        f"&H00000000,{negrita},0,0,0,100,100,1,0,1,2,0,5,40,40,0,1",
        "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for i, c in enumerate(cs):
        ini = c[0]["s"]
        fin = cs[i + 1][0]["s"] if i + 1 < len(cs) else c[-1]["e"] + 0.4
        fin = min(fin, c[-1]["e"] + 0.8)
        lineas.append(f"Dialogue: 0,{S.ass_tiempo(ini)},{S.ass_tiempo(fin)},"
                      f"Sub,,0,0,0,,{{\\pos({ANCHO // 2},{Y_SUB + H_SUB // 2})}}"
                      f"{' '.join(p['t'] for p in c)}")
    Path(ruta).write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return cs


def ancho_max(k, cs):
    v = L.VERSIONES[k]
    f = ImageFont.truetype(str(FUENTES / v["ttf"]), v["tamano"])
    return max((f.getlength(" ".join(p["t"] for p in c)) + len(c), " ".join(p["t"] for p in c))
               for c in cs)


def mascara(ruta):
    m = Image.new("L", (ANCHO, H_CAM), 0)
    # redondeada solo arriba (contra la franja negra); abajo toca el borde del cuadro
    ImageDraw.Draw(m).rounded_rectangle((0, 0, ANCHO - 1, H_CAM - 1 + RADIO), radius=RADIO, fill=255)
    m.save(ruta)


# ------------------------------------------------------------------ audio
def cortes_audio(k):
    """La voz de la version k: las piezas pegadas y con su velocidad, 8 ms de fundido en los bordes."""
    partes, etq = [], []
    for j, (parte, a, b) in enumerate(mapa_version(k)):
        e = 0 if parte != "cuerpo" else 1
        d = (b - a) / FPS
        partes.append(f"[{e}:a]atrim=start={a / FPS:.4f}:end={b / FPS:.4f},asetpts=PTS-STARTPTS,"
                      f"aformat=sample_rates=48000:channel_layouts=stereo,"
                      f"afade=t=in:d=0.008,afade=t=out:st={d - 0.008:.4f}:d=0.008[a{j}]")
        etq.append(f"[a{j}]")
    vel = L.VERSIONES[k]["vel"]
    tempo = f",atempo={vel}" if vel != 1 else ""
    return ";".join(partes) + f";{''.join(etq)}concat=n={len(etq)}:v=0:a=1{tempo}[voz]"


def medir(args_entrada, filtro, salida_etq):
    r = subprocess.run(["ffmpeg", "-hide_banner", *args_entrada, "-filter_complex",
                        f"{filtro};[{salida_etq}]ebur128=peak=true[m]", "-map", "[m]", "-f", "null", "-"],
                       capture_output=True, text=True, check=True)
    tail = r.stderr[r.stderr.rfind("Summary:"):]
    return float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1))


# El AAC a 192k puede sumar 2 o 3 dB de pico en un ataque seco: a 256k y con corte en 18 kHz (nada
# de la voz) el pico queda por debajo de -1 dBTP.
def audio(k, ruta):
    """La voz a -14 LUFS, con un limitador a -3 dBFS (a -2, el AAC puede pasar de -1 dBTP)."""
    v = L.VERSIONES[k]
    ent = ["-i", str(L.ruta(v["hook"])), "-i", str(L.ruta("cuerpo"))]
    voz = cortes_audio(k)
    i_voz = medir(ent, voz, "voz")
    g_voz = VOZ_LUFS - i_voz
    # el limitador se come casi 1 dB: se mide lo que salió y se corrige la ganancia
    for _ in range(3):
        subprocess.run(["ffmpeg", "-v", "error", "-y", *ent, "-filter_complex",
                        f"{voz};[voz]volume={g_voz:.2f}dB,alimiter=limit=0.71:attack=5:release=50:level=false[mix]",
                        "-map", "[mix]", "-c:a", "pcm_s16le", str(ruta)], check=True)
        sale = medir(["-i", str(ruta)], "[0:a]anull[voz]", "voz")
        if abs(sale - VOZ_LUFS) < 0.3:
            break
        g_voz += VOZ_LUFS - sale
    return {"voz_original_lufs": i_voz, "ganancia_voz_db": round(g_voz, 2), "voz_final_lufs": sale}


# ------------------------------------------------------------------ video
def filtro_video(k, subs):
    v = L.VERSIONES[k]
    piezas = mapa_version(k)
    cam, pan = [], []
    for j, (parte, a, b) in enumerate(piezas):
        e_cam, e_pan = (0, 2) if parte != "cuerpo" else (1, 3)     # 2: la franja del gancho de esta version
        cam.append(f"[{e_cam}:v]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS[c{j}]")
        pan.append(f"[{e_pan}:v]trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS[p{j}]")
    n = len(piezas)
    x, y, cw, ch = CAM_CROP
    total = sum(b - a for _, a, b in piezas)
    return ";".join(cam + pan) + (
        f";{''.join(f'[c{j}]' for j in range(n))}concat=n={n}:v=1:a=0,"
        f"crop={cw}:{ch}:{x}:{y},scale={ANCHO}:{H_CAM}:flags=lanczos,format=rgba[cam];"
        f"[4:v]format=gray,scale={ANCHO}:{H_CAM}[m];[cam][m]alphamerge[camm];"
        f"{''.join(f'[p{j}]' for j in range(n))}concat=n={n}:v=1:a=0[pan];"
        f"color=black:{ANCHO}x{ALTO}:r={FPS}:d={total / FPS:.4f}[bg];"
        f"[bg][pan]overlay=0:{Y_PANT}:shortest=1[t1];[t1][camm]overlay=0:{Y_CAM}[t2];"
        f"[t2]setpts=PTS/{v['vel']},fps={FPS},subtitles={subs}:fontsdir='{FUENTES_FF}'[v]"), total


def version(k):
    v = L.VERSIONES[k]
    pal, _ = palabras_version(k)
    subs = f"subs_v{k}.ass"
    cs = escribir_ass(k, pal, AQUI / subs)
    ancho, largo = ancho_max(k, cs)
    if ancho > ANCHO - 80:
        sys.exit(f"v{k}: un subtitulo no entra ({ancho:.0f} px: {largo}): bajar el tamano")
    wav = AQUI / f"_audio_v{k}.wav"
    niveles = audio(k, wav)
    fil, total = filtro_video(k, subs)
    n_final = round(total / v["vel"])
    SALIDA.mkdir(parents=True, exist_ok=True)
    salida = SALIDA / f"pizarra_v{k}_{v['hook']}{SUFIJO}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(L.ruta(v["hook"])), "-i", str(L.ruta("cuerpo")),
                    "-i", str(AQUI / f"_banda_{v['hook']}.mp4"), "-i", str(AQUI / "_banda_cuerpo.mp4"),
                    "-loop", "1", "-i", str(AQUI / "mascara.png"), "-i", str(wav),
                    "-filter_complex", fil, "-map", "[v]", "-map", "5:a",
                    "-frames:v", str(n_final), "-c:v", "libx264", "-preset", "slow", "-crf", "19",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-cutoff", "18000", "-ar", "48000",
                    "-movflags", "+faststart", str(salida)], check=True, cwd=AQUI)
    print(f"v{k} -> {salida.name} · {n_final} cuadros · {len(cs)} subtitulos · {v['fuente']} "
          f"{v['tamano']} (el mas ancho {ancho:.0f} px) · {niveles}", flush=True)
    return niveles


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("versiones", nargs="*", type=int)
    ap.add_argument("--fotos", default=None, help="v:segundo,segundo (segundos del video final)")
    ap.add_argument("--usar-banda", action="store_true")
    a = ap.parse_args()
    if not (AQUI / "mascara.png").exists():
        mascara(AQUI / "mascara.png")

    if a.fotos:
        k, segs = a.fotos.split(":")
        k = int(k)
        (AQUI / "fotos").mkdir(exist_ok=True)
        vel = L.VERSIONES[k]["vel"]
        for s in [float(x) for x in segs.split(",")]:
            t = s * vel                                   # antes de la velocidad
            for parte, a0, b0 in mapa_version(k):
                if t < (b0 - a0) / FPS:
                    break
                t -= (b0 - a0) / FPS
            ts = t + a0 / FPS
            carpeta = f"spec_{parte}"
            im = Image.new("RGB", (ANCHO, ALTO))
            im.paste(Image.open(AQUI / "cuadros" / carpeta / f"f_{int(round(ts * FPS)):05d}.jpg"), (0, Y_PANT))
            r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{ts:.3f}", "-i", str(L.ruta(parte)),
                                "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-"],
                               capture_output=True, check=True)
            cam = Image.open(io.BytesIO(r.stdout)).convert("RGB")
            x, y, cw, ch = CAM_CROP
            cam = cam.crop((x, y, x + cw, y + ch)).resize((ANCHO, H_CAM), Image.LANCZOS)
            im.paste(cam, (0, Y_CAM), Image.open(AQUI / "mascara.png").convert("L"))
            out = AQUI / "fotos" / f"v{k}_{s:05.2f}.png"
            im.save(out)
            print("->", out.name, f"({parte} {ts:.2f} s)")
        return

    if not a.usar_banda:
        for h in sorted({v["hook"] for v in L.VERSIONES.values()}):
            empaquetar(f"spec_{h}", AQUI / f"_banda_{h}.mp4")
        empaquetar("spec_cuerpo", AQUI / "_banda_cuerpo.mp4")
    niveles = {}
    for k in a.versiones or sorted(L.VERSIONES):
        niveles[k] = version(k)
    json.dump(niveles, open(AQUI / "niveles.json", "w"), indent=1)


if __name__ == "__main__":
    main()
