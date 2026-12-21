"""Corta el video segun el plan y recalcula los timestamps a la linea nueva.

Dos salidas, y la segunda importa tanto como la primera:

1. El video cortado y pegado.
2. `words_cortado.json`: cada palabra reubicada en la linea de tiempo NUEVA.
   Sacar minutos del medio corre todo lo que venia despues; sin este recalculo
   los subtitulos y los graficos quedan descolocados.

Asignacion por punto medio: una palabra pertenece al segmento donde cae su
`(start+end)/2`. Asi una palabra que queda justo sobre el borde del corte cae de
un lado o del otro, pero no se pierde. Los bordes se recortan al segmento para
que ninguna palabra sobresalga del tramo que efectivamente quedo en el video.

Uso:  python scripts/apply_cut.py [--fuente work/proxy/proxy.mp4]
Sale: output/reel_cortado.mp4
      work/transcript/words_cortado.json
"""
from __future__ import annotations

import argparse
from pathlib import Path

from common import OUTPUT, WORK, die, ffprobe, fmt_ts, read_json, run, write_json

PLAN = WORK / "plan_corte.json"
PROXY = WORK / "proxy" / "proxy.mp4"
WORDS = WORK / "transcript" / "words.json"
OUT_VIDEO = OUTPUT / "reel_cortado.mp4"
OUT_WORDS = WORK / "transcript" / "words_cortado.json"


def cortar(fuente: Path, segmentos: list[dict], destino: Path,
           escala: tuple[int, int] | None = None,
           preset: str = "veryfast", crf: str = "20",
           recorte: str | None = None, fps: int | None = None) -> Path:
    """Un solo pase de ffmpeg: trim de cada segmento + concat.

    `escala` sirve para cortar del crudo en alta y entregar ya en la resolución
    final: escalar despues seria un segundo encode encima del primero.

    `recorte` es un `w:h:x:y` de ffmpeg y sirve para sacar lo que no es la pieza
    la barra del navegador cuando el crudo es una grabacion de pantalla que no
    se hizo en pantalla completa. Va ANTES del escalado, porque cambia el
    aspecto y es ese aspecto nuevo el que tiene que entrar al lienzo final.
    Recortar aparte seria un segundo encode encima del primero, que es
    exactamente lo que este corte de una sola pasada existe para evitar.
    """
    # Con --fps, la grilla se fuerza DENTRO de cada segmento y no al final.
    # Si se fuerza solo en la salida, cada segmento aporta su propio redondeo:
    # esta camara graba a 30,0032 fps y en 31 segmentos el corte salio 5 cuadros
    # mas largo que el mismo plan aplicado a la pantalla (2026-09-09). Cinco
    # cuadros no se ven, pero los dos archivos ya no se pueden apilar a ciegas,
    # que es justamente para lo que se cortan iguales.
    ffps = f",fps={fps}" if fps else ""
    partes, etiquetas = [], []
    for i, s in enumerate(segmentos):
        partes.append(
            f"[0:v]trim=start={s['ini']:.6f}:end={s['fin']:.6f},"
            f"setpts=PTS-STARTPTS{ffps}[v{i}];"
            f"[0:a]atrim=start={s['ini']:.6f}:end={s['fin']:.6f},"
            f"asetpts=PTS-STARTPTS[a{i}];"
        )
        etiquetas.append(f"[v{i}][a{i}]")

    # El escalado va UNA vez, despues del concat, y no dentro de cada trim:
    # los segmentos salen todos del mismo archivo, asi que el resultado es el
    # mismo y el filtro no se multiplica por la cantidad de cortes.
    cadena = []
    if recorte:
        cadena.append(f"crop={recorte}")
    if escala:
        w, h = escala
        cadena.append(f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos")
        cadena.append(f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black")
        cadena.append("setsar=1")
    if cadena:
        salida_v = (f"concat=n={len(segmentos)}:v=1:a=1[vc][a];"
                    f"[vc]{','.join(cadena)}[v]")
    else:
        salida_v = f"concat=n={len(segmentos)}:v=1:a=1[v][a]"
    fc = "".join(partes) + "".join(etiquetas) + salida_v

    destino.parent.mkdir(parents=True, exist_ok=True)
    # El filtro va por ARCHIVO, no por linea de comandos. Con 127 segmentos el
    # string pasa los 32 KB que aguanta CreateProcess en Windows y el corte
    # muere con "el nombre del archivo es demasiado largo". Paso en un video de
    # 34 minutos; con reels de 10 cortes nunca se habia notado.
    guion_fc = destino.parent / f".filtro-{destino.stem}.txt"
    guion_fc.write_text(fc, encoding="utf-8")

    run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-stats",
        "-i", str(fuente),
        "-filter_complex_script", str(guion_fc), "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-preset", preset, "-crf", crf, "-pix_fmt", "yuv420p",
        *(["-r", str(fps)] if fps else []),
        # Keyframe por segundo: el renderer necesita seek denso para extraer
        # los cuadros sin trabarse (avisa "sparse keyframes" si no está).
        "-g", "30", "-keyint_min", "30", "-sc_threshold", "0",
        "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
        "-movflags", "+faststart",
        str(destino),
    ])
    guion_fc.unlink(missing_ok=True)
    return destino


def remapear(words: list[dict], segmentos: list[dict]) -> tuple[list[dict], int]:
    """Reubica cada palabra en la linea de tiempo nueva. Devuelve (palabras, descartadas)."""
    nuevas, descartadas = [], 0
    for w in words:
        medio = (w["start"] + w["end"]) / 2.0
        seg = next((s for s in segmentos if s["ini"] <= medio < s["fin"]), None)
        if seg is None:
            descartadas += 1
            continue
        desplazamiento = seg["nuevo_ini"] - seg["ini"]
        # Los extremos se recortan al segmento: una palabra no puede sobresalir
        # del tramo que realmente quedo en el video.
        ini = max(w["start"], seg["ini"]) + desplazamiento
        fin = min(w["end"], seg["fin"]) + desplazamiento
        nuevas.append({
            "text": w["text"],
            "start": round(ini, 3),
            "end": round(max(fin, ini + 0.01), 3),
            "confidence": w.get("confidence"),
            "start_original": w["start"],
            "segmento": seg["n"],
        })
    return nuevas, descartadas


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fuente", default=str(PROXY))
    ap.add_argument("--salida", default=str(OUT_VIDEO))
    ap.add_argument("--escalar", action="store_true",
                    help="escala a la resolución de render de source_info.json "
                         "(para cortar del crudo y entregar en un solo encode)")
    ap.add_argument("--preset", default="veryfast")
    ap.add_argument("--crf", default="20")
    ap.add_argument("--recorte", default=None, metavar="W:H:X:Y",
                    help="recorta antes de escalar (ej: in_w:2010:0:150 para sacar "
                         "la barra del navegador de una grabación de pantalla)")
    ap.add_argument("--plan", default=str(PLAN),
                    help="plan de corte a usar (por defecto work/plan_corte.json)")
    ap.add_argument("--fps", type=int, default=None,
                    help="fuerza cuadros por segundo constantes en la salida. Sirve "
                         "cuando el corte tiene que quedar cuadro a cuadro igual que "
                         "otro render del mismo plan (camara y pantalla de una misma "
                         "grabacion, para poder apilarlos sin volver a alinear)")
    ap.add_argument("--solo-video", action="store_true",
                    help="no remapea la transcripción: sirve para re-renderizar "
                         "un master ya verificado con otro recorte o escala")
    args = ap.parse_args()

    escala = None
    if args.escalar:
        info = read_json(WORK / "source_info.json")
        d = info["decision"]
        escala = (d["render_w"], d["render_h"])

    plan_path = Path(args.plan)
    if not plan_path.exists():
        die(f"No existe {plan_path}. Corre antes: python scripts/select_takes.py")
    plan = read_json(plan_path)
    segmentos = plan["segmentos"]
    fuente = Path(args.fuente)
    if not fuente.exists():
        die(f"No existe {fuente}. Corre antes: python scripts/make_proxy.py")

    print(f"Cortando {len(segmentos)} segmentos de {fuente.name} ...")
    for s in segmentos:
        print(f"  seg {s['n']:>2}  {fmt_ts(s['ini'])} → {fmt_ts(s['fin'])}  "
              f"({s['duracion']:>6.2f}s)  → {fmt_ts(s['nuevo_ini'])}  lineas {s['lineas']}")

    if args.recorte:
        print(f"  recortando {args.recorte} antes de escalar")
    if escala:
        print(f"  escalando a {escala[0]}x{escala[1]} en la misma pasada "
              f"(preset {args.preset}, crf {args.crf})")
    destino = cortar(fuente, segmentos, Path(args.salida), escala,
                     args.preset, args.crf, args.recorte, args.fps)

    if args.solo_video:
        meta = ffprobe(destino)
        print(f"\n-> {destino}")
        print(f"   {float(meta['format']['duration']):.2f}s · "
              f"{meta['streams'][0]['width']}x{meta['streams'][0]['height']}")
        print("   sin remapeo de transcripción (--solo-video)")
        return

    words = read_json(WORDS)
    nuevas, descartadas = remapear(words, segmentos)
    write_json(OUT_WORDS, nuevas)

    meta = ffprobe(destino)
    real = float(meta["format"]["duration"])
    esperada = plan["resumen"]["duracion_final_s"]

    print(f"\n-> {destino}")
    print(f"   {real:.2f}s reales / {esperada:.2f}s planificados "
          f"(desvío {abs(real - esperada):.2f}s)")
    print(f"-> {OUT_WORDS}")
    print(f"   {len(nuevas)} palabras reubicadas · {descartadas} descartadas "
          f"(cayeron en material cortado)")
    print("   OJO: esto remapea la transcripción del crudo, que tiene los tiempos "
          "corridos\n        donde hubo trabas. Para los subtítulos usa "
          "work/transcript/words_final.json,\n        que verify_cut.py lee del "
          "video ya cortado.")
    if nuevas:
        print(f"   primera: '{nuevas[0]['text']}' {nuevas[0]['start']:.2f}s "
              f"(era {nuevas[0]['start_original']:.2f}s)")
        print(f"   última : '{nuevas[-1]['text']}' {nuevas[-1]['start']:.2f}s "
              f"(era {nuevas[-1]['start_original']:.2f}s)")


if __name__ == "__main__":
    main()
