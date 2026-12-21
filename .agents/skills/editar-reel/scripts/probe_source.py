"""Detecta el formato del crudo y decide el target de render.

El formato NO se pregunta: se deduce del propio video.
  aspect < 1  -> reel vertical   1080x1920 (9:16)
  aspect > 1  -> youtube horiz.  1920x1080 (16:9)
  aspect == 1 -> cuadrado: se trata como vertical (uso principal = reel)

Si el crudo no es exactamente 9:16 o 16:9, se escala para entrar completo
y se completa con barras (pad). Nunca se deforma ni se recorta.

Uso:  python scripts/probe_source.py [ruta_video]
Sale: work/source_info.json
"""
from __future__ import annotations

import sys
from fractions import Fraction
from pathlib import Path

from common import WORK, ffprobe, find_source, write_json

TARGETS = {
    "vertical": {"w": 1080, "h": 1920, "aspect_label": "9:16", "formato": "reel vertical"},
    "horizontal": {"w": 1920, "h": 1080, "aspect_label": "16:9", "formato": "youtube horizontal"},
}


def rotation_of(stream: dict) -> int:
    """Grados de rotacion declarados en metadata (celulares suelen usarlo)."""
    for sd in stream.get("side_data_list") or []:
        if "rotation" in sd:
            return int(abs(float(sd["rotation"]))) % 360
    tag = (stream.get("tags") or {}).get("rotate")
    return int(abs(float(tag))) % 360 if tag else 0


def probe(path: Path) -> dict:
    meta = ffprobe(path)
    video = next((s for s in meta["streams"] if s["codec_type"] == "video"), None)
    audio = next((s for s in meta["streams"] if s["codec_type"] == "audio"), None)
    if video is None:
        raise SystemExit("ERROR: el archivo no tiene pista de video.")

    w, h = int(video["width"]), int(video["height"])
    rot = rotation_of(video)
    if rot in (90, 270):  # el contenedor lo va a rotar al reproducir
        w, h = h, w

    # SAR != 1:1 significa pixeles no cuadrados: el aspecto real cambia.
    sar = Fraction(*(int(x) for x in (video.get("sample_aspect_ratio") or "1:1").split(":"))) \
        if ":" in (video.get("sample_aspect_ratio") or "1:1") else Fraction(1)
    if sar <= 0:
        sar = Fraction(1)
    display_w = w * float(sar)
    aspect = display_w / h

    orient = "vertical" if aspect < 1 else ("horizontal" if aspect > 1 else "vertical")
    target = TARGETS[orient]
    target_aspect = target["w"] / target["h"]
    # Tolerancia de 1% para no padear por errores de redondeo del encoder.
    needs_pad = abs(aspect - target_aspect) / target_aspect > 0.01

    fps_raw = video.get("avg_frame_rate") or video.get("r_frame_rate") or "0/1"
    num, _, den = fps_raw.partition("/")
    fps = float(num) / float(den or 1) if float(den or 1) else 0.0

    info = {
        "source": {
            "path": str(path),
            "nombre": path.name,
            "size_bytes": int(meta["format"]["size"]),
            "size_gb": round(int(meta["format"]["size"]) / 1024**3, 2),
            "duracion_s": round(float(meta["format"]["duration"]), 3),
            "ancho": w,
            "alto": h,
            "rotacion": rot,
            "sar": str(sar),
            "aspect": round(aspect, 6),
            "fps": round(fps, 3),
            "codec_video": video["codec_name"],
            "pix_fmt": video.get("pix_fmt"),
            "codec_audio": audio["codec_name"] if audio else None,
            "audio_sample_rate": int(audio["sample_rate"]) if audio else None,
            "audio_canales": int(audio["channels"]) if audio else None,
        },
        "decision": {
            "orientacion": orient,
            "formato": target["formato"],
            "aspect_target": target["aspect_label"],
            "render_w": target["w"],
            "render_h": target["h"],
            "necesita_barras": needs_pad,
            "motivo": (
                f"aspect {aspect:.4f} != {target_aspect:.4f} -> se completa con barras"
                if needs_pad else
                f"aspect {aspect:.4f} coincide con {target['aspect_label']} -> escalado directo"
            ),
        },
    }
    return info


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else find_source()
    info = probe(path)
    out = write_json(WORK / "source_info.json", info)

    s, d = info["source"], info["decision"]
    print(f"Crudo      : {s['nombre']}  ({s['size_gb']} GB)")
    print(f"Resolucion : {s['ancho']}x{s['alto']} @ {s['fps']} fps  ({s['codec_video']}, {s['pix_fmt']})")
    print(f"Duracion   : {s['duracion_s']} s")
    print(f"Audio      : {s['codec_audio']} {s['audio_sample_rate']} Hz, {s['audio_canales']} canales")
    print(f"FORMATO    : {d['formato']} ({d['aspect_target']}) -> render {d['render_w']}x{d['render_h']}")
    print(f"Barras     : {'SI' if d['necesita_barras'] else 'no hacen falta'}: {d['motivo']}")
    print(f"-> {out}")


if __name__ == "__main__":
    main()
