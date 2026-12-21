"""Saca N frames repartidos del video y los pega en una sola imagen.

Sirve para mirar el encuadre real antes de diseñar nada encima: donde cae la
cara, donde caen las manos, que zonas no se pueden tapar.

Los frames se toman en los centros de N tramos iguales (evita el frame 0 negro
y el ultimo frame cortado). La grilla se arma en fila para verticales y en
cuadricula para horizontales, para que la hoja entre comoda en pantalla.

Uso:  python scripts/contact_sheet.py [--n 4] [--alto 640] [ruta_video]
Sale: work/frames/frame_01..N.jpg  +  work/frames/contact_sheet.jpg
"""
from __future__ import annotations

import argparse
from pathlib import Path

from common import WORK, ffprobe, find_source, read_json, run, write_json

FRAMES = WORK / "frames"


def grab(src: Path, t: float, dst: Path, alto: int) -> Path:
    run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1",
        "-vf", f"scale=-2:{alto}:flags=lanczos",
        "-q:v", "3", str(dst),
    ])
    return dst


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video", nargs="?")
    ap.add_argument("--n", type=int, default=4, help="cantidad de frames")
    ap.add_argument("--alto", type=int, default=640, help="alto de cada frame en px")
    ap.add_argument("--cols", type=int, help="columnas de la hoja (por defecto se deduce)")
    ap.add_argument("--out", help="nombre del archivo de salida")
    ap.add_argument("--tiempos", help="segundos separados por coma, en vez de repartir")
    args = ap.parse_args()

    src = Path(args.video) if args.video else find_source()
    info_path = WORK / "source_info.json"
    info = read_json(info_path) if info_path.exists() else None
    dur = info["source"]["duracion_s"] if info else float(ffprobe(src)["format"]["duration"])
    vertical = (info["decision"]["orientacion"] == "vertical") if info else True

    FRAMES.mkdir(parents=True, exist_ok=True)
    if args.tiempos:
        tiempos = [float(x) for x in args.tiempos.split(",") if x.strip()]
        args.n = len(tiempos)
    else:
        # Centro de cada tramo: para n=4 -> 12.5%, 37.5%, 62.5%, 87.5% del video.
        tiempos = [dur * (i + 0.5) / args.n for i in range(args.n)]

    paths = []
    for i, t in enumerate(tiempos, 1):
        p = grab(src, t, FRAMES / f"frame_{i:02d}.jpg", args.alto)
        paths.append(p)
        print(f"  frame {i}: t={t:7.2f}s -> {p.name}")

    # Verticales en una fila; horizontales en cuadricula de 2 columnas.
    cols = args.cols or (args.n if vertical else 2)
    filas = -(-args.n // cols)
    sheet = FRAMES / (args.out or "contact_sheet.jpg")

    # Cada frame se enmarca con un borde blanco y despues se apilan con xstack.
    # (tile no sirve aquí: opera sobre un unico stream, no sobre N inputs.)
    m = 10
    pads = "".join(
        f"[{i}:v]pad=iw+{2*m}:ih+{2*m}:{m}:{m}:color=white[p{i}];"
        for i in range(args.n)
    )
    celdas = [f"[p{i}]" for i in range(args.n)]
    layout = "|".join(
        f"{'+'.join(['w0'] * (i % cols)) or '0'}_{'+'.join(['h0'] * (i // cols)) or '0'}"
        for i in range(args.n)
    )
    fc = pads + "".join(celdas) + f"xstack=inputs={args.n}:layout={layout}[out]"

    run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        *sum([["-i", str(p)] for p in paths], []),
        "-filter_complex", fc, "-map", "[out]",
        "-q:v", "2", str(sheet),
    ])
    print(f"   hoja: {cols}x{filas}")

    write_json(FRAMES / "frames_index.json", {
        "duracion_s": dur,
        "frames": [{"n": i, "t_s": round(t, 3), "archivo": p.name}
                   for i, (t, p) in enumerate(zip(tiempos, paths), 1)],
        "contact_sheet": sheet.name,
        "grilla": f"{cols}x{-(-args.n // cols)}",
    })
    print(f"-> {sheet}")


if __name__ == "__main__":
    main()
