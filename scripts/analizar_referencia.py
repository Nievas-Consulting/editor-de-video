"""Mide un video de referencia: el tipo de edición que le gusta al dueño.

El dueño deja en referencias/ un video cuya edición quiere imitar (no su contenido).
Este script saca los datos que se pueden medir, para que la IA no adivine el ritmo:

- formato, duración y cuadros por segundo;
- los cortes de plano (detección de escena de ffmpeg): cuántos hay, cada cuánto,
  cuánto tarda el primero;
- las pausas que quedaron en el audio (dice qué tan apretado está cortado);
- el volumen general (LUFS);
- una hoja con un cuadro de cada plano, para que la IA mire subtítulos, colores,
  tipografía, encuadre, gráficos y transiciones.

Con --palabras además transcribe y mide palabras por minuto y cuánto tarda en
empezar a hablar. Esa parte usa la transcripción del editor: con AssemblyAI se
paga (se pide el OK antes); con TRANSCRIPCION=local en el .env no cuesta.

Uso:  python scripts/analizar_referencia.py referencias/<video> [--palabras] [--umbral 0.3]
Sale: work/referencias/<nombre>/analisis.json  +  hoja.jpg  +  cuadros/
"""
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path

from common import WORK, die, ffprobe, run, write_json

MAX_CUADROS = 16


def cortes_de_plano(src: Path, umbral: float) -> list[float]:
    """Segundos donde cambia la imagen. Se mide sobre una copia chica: es mucho más rápido.

    Un corte entre dos tomas del mismo plano (lo típico de un video hablando a cámara) cambia
    poco la imagen: con un umbral fijo no se ve. Por eso cuenta como corte un salto fuerte
    (>= umbral) o un pico claro frente a los cuadros vecinos.
    """
    import statistics
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(src), "-an", "-vf",
         "scale=320:-2,select='gte(scene,0)',metadata=print:key=lavfi.scene_score", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    puntos, t = [], None
    for linea in proc.stderr.splitlines():
        m = re.search(r"pts_time:([0-9.]+)", linea)
        if m:
            t = float(m.group(1))
        m = re.search(r"scene_score=([0-9.]+)", linea)
        if m and t is not None:
            puntos.append((t, float(m.group(1))))
    cortes: list[float] = []
    for i, (t, s) in enumerate(puntos):
        vecinos = [x[1] for x in puntos[max(0, i - 15):i] + puntos[i + 1:i + 16]]
        base = statistics.median(vecinos) if vecinos else 0.0
        if s >= umbral or (s >= 0.04 and s > 6 * max(base, 0.003)):
            if not cortes or t - cortes[-1] > 0.25:
                cortes.append(t)
    return cortes


def pausas(src: Path, minimo: float = 0.4) -> list[tuple[float, float]]:
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(src), "-vn", "-af",
         f"silencedetect=noise=-35dB:d={minimo}", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    ini = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", proc.stderr)]
    fin = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", proc.stderr)]
    return list(zip(ini, fin))


def volumen(src: Path) -> float | None:
    proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(src), "-vn", "-af", "ebur128", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.findall(r"I:\s+(-?[0-9.]+) LUFS", proc.stderr)
    return float(m[-1]) if m else None


def cuadro(src: Path, t: float, dst: Path, alto: int = 480) -> Path:
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", str(src),
         "-frames:v", "1", "-vf", f"scale=-2:{alto}:flags=lanczos", "-q:v", "3", str(dst)])
    return dst


def hoja(paths: list[Path], dst: Path, vertical: bool) -> None:
    from PIL import Image, ImageDraw
    imgs = [Image.open(p) for p in paths]
    cols = 8 if vertical else 4
    w, h = imgs[0].size
    m = 8
    filas = -(-len(imgs) // cols)
    lienzo = Image.new("RGB", (cols * (w + m) + m, filas * (h + m) + m), "white")
    d = ImageDraw.Draw(lienzo)
    for i, im in enumerate(imgs):
        x, y = m + (i % cols) * (w + m), m + (i // cols) * (h + m)
        lienzo.paste(im.resize((w, h)), (x, y))
        d.rectangle([x, y, x + 28, y + 20], fill="black")
        d.text((x + 6, y + 4), str(i + 1), fill="white")
    lienzo.save(dst, quality=88)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--palabras", action="store_true", help="transcribir y medir el ritmo de la voz")
    ap.add_argument("--umbral", type=float, default=0.3, help="sensibilidad del corte de plano (0 a 1)")
    args = ap.parse_args()

    src = Path(args.video)
    if not src.exists():
        die(f"No existe {src}")
    info = ffprobe(src)
    v = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
    if not v:
        die(f"{src.name} no tiene video. Si es una imagen, la IA la mira directo; no hace falta medirla.")
    ancho, alto = int(v["width"]), int(v["height"])
    rot = int((v.get("tags") or {}).get("rotate", 0) or 0)
    if rot in (90, 270):
        ancho, alto = alto, ancho
    dur = float(info["format"]["duration"])
    num, _, den = (v.get("avg_frame_rate") or "0/1").partition("/")
    fps = round(float(num) / float(den or 1), 2) if float(den or 1) else None

    sal = WORK / "referencias" / src.stem
    (sal / "cuadros").mkdir(parents=True, exist_ok=True)

    print(f"Midiendo {src.name} ({dur:.1f} s) ...", flush=True)
    cortes = [t for t in cortes_de_plano(src, args.umbral) if 0.2 < t < dur - 0.2]
    bordes = [0.0, *cortes, dur]
    planos = [round(b - a, 2) for a, b in zip(bordes, bordes[1:])]
    huecos = pausas(src)
    lufs = volumen(src)

    # Un cuadro por plano (en su centro); si hay muchos, repartidos.
    centros = [(a + b) / 2 for a, b in zip(bordes, bordes[1:])]
    if len(centros) > MAX_CUADROS:
        paso = len(centros) / MAX_CUADROS
        centros = [centros[int(i * paso)] for i in range(MAX_CUADROS)]
    paths = [cuadro(src, t, sal / "cuadros" / f"cuadro_{i:02d}.jpg") for i, t in enumerate(centros, 1)]
    hoja(paths, sal / "hoja.jpg", vertical=alto > ancho)

    analisis = {
        "video": src.name,
        "formato": {"ancho": ancho, "alto": alto, "orientacion": "vertical" if alto > ancho else "horizontal",
                    "duracion_s": round(dur, 2), "fps": fps},
        "cortes": {
            "cantidad": len(cortes),
            "por_minuto": round(len(cortes) / dur * 60, 1) if dur else None,
            "plano_promedio_s": round(sum(planos) / len(planos), 2) if planos else None,
            "plano_mas_largo_s": max(planos) if planos else None,
            "primer_corte_s": round(cortes[0], 2) if cortes else None,
            "tiempos_s": [round(t, 2) for t in cortes],
            "umbral": args.umbral,
        },
        "audio": {
            "pausas_de_mas_de_0_4_s": len(huecos),
            "pausa_mas_larga_s": round(max((b - a for a, b in huecos), default=0), 2),
            "volumen_lufs": lufs,
        },
        "cuadros": [{"n": i, "t_s": round(t, 2), "archivo": p.name} for i, (t, p) in enumerate(zip(centros, paths), 1)],
        "nota": "Los cortes son cambios de imagen: cuentan los cambios de plano, los saltos entre tomas y los "
                "gráficos que entran de golpe. Un salto entre tomas casi iguales puede no verse: las pausas del "
                "audio y la hoja completan la lectura.",
    }

    if args.palabras:
        from transcribe import transcribir  # respeta TRANSCRIPCION=local
        audio = WORK / "referencias" / src.stem / "audio_16k.wav"
        run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src),
             "-vn", "-ac", "1", "-ar", "16000", str(audio)])
        data = transcribir(audio)
        words = data.get("words") or []
        if words:
            habla = (words[-1]["end"] - words[0]["start"]) / 1000.0
            analisis["voz"] = {
                "palabras": len(words),
                "palabras_por_minuto": round(len(words) / habla * 60) if habla > 0 else None,
                "empieza_a_hablar_s": round(words[0]["start"] / 1000.0, 2),
            }

    write_json(sal / "analisis.json", analisis)
    c = analisis["cortes"]
    print(f"  {analisis['formato']['orientacion']}, {dur:.1f} s, {fps} cps")
    print(f"  cortes de plano: {c['cantidad']} ({c['por_minuto']} por minuto), plano promedio {c['plano_promedio_s']} s, "
          f"primer corte a los {c['primer_corte_s']} s")
    print(f"  pausas de más de 0,4 s: {analisis['audio']['pausas_de_mas_de_0_4_s']}, volumen {lufs} LUFS")
    if "voz" in analisis:
        print(f"  voz: {analisis['voz']['palabras_por_minuto']} palabras por minuto, "
              f"empieza a hablar a los {analisis['voz']['empieza_a_hablar_s']} s")
    print(f"-> {sal / 'analisis.json'}")
    print(f"-> {sal / 'hoja.jpg'}  (mírala: subtítulos, colores, tipografía, encuadre, gráficos)")


if __name__ == "__main__":
    main()
