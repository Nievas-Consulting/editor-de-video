"""Genera una copia liviana (proxy) del crudo para trabajar y previsualizar.

- Respeta el formato del original (lo lee de work/source_info.json).
- Si el original no es exactamente 9:16 o 16:9, escala para entrar completo
  y completa con barras negras. Nunca deforma ni recorta.
- H.264 8-bit yuv420p: se abre en cualquier lado y no arrastra el HEVC 10-bit.

Uso:  python scripts/make_proxy.py [ruta_video]
Sale: work/proxy/proxy.mp4
"""
from __future__ import annotations

import sys
from pathlib import Path

from common import WORK, ffprobe, find_source, read_json, run
from probe_source import probe

OUT = WORK / "proxy" / "proxy.mp4"


def build_filter(w: int, h: int) -> str:
    """Escala conservando aspecto y rellena con barras hasta WxH exactos."""
    return (
        f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos,"
        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,"
        f"setsar=1,format=yuv420p"
    )


def make(src: Path, decision: dict, dst: Path = OUT) -> Path:
    w, h = decision["render_w"], decision["render_h"]
    dst.parent.mkdir(parents=True, exist_ok=True)
    run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-stats",
        "-i", str(src),
        "-vf", build_filter(w, h),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-pix_fmt", "yuv420p",
        # Un keyframe por segundo. Sin esto libx264 usa GOP de 250 (8.3 s) y el
        # renderer de HyperFrames avisa "sparse keyframes → seek failures and
        # frame freezing" al extraer los cuadros.
        "-g", "30", "-keyint_min", "30", "-sc_threshold", "0",
        "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
        "-movflags", "+faststart",
        str(dst),
    ])
    return dst


def main() -> None:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else find_source()
    info_path = WORK / "source_info.json"
    info = read_json(info_path) if info_path.exists() else probe(src)
    d = info["decision"]

    print(f"Proxy {d['render_w']}x{d['render_h']} ({d['formato']}) desde {src.name} ...")
    dst = make(src, d)

    meta = ffprobe(dst)
    v = next(s for s in meta["streams"] if s["codec_type"] == "video")
    orig_mb = info["source"]["size_bytes"] / 1024**2
    new_mb = int(meta["format"]["size"]) / 1024**2
    print(f"-> {dst}")
    print(f"   {v['width']}x{v['height']}, {new_mb:.1f} MB "
          f"(el original pesa {orig_mb:.0f} MB: {orig_mb / new_mb:.0f}x mas liviano)")


if __name__ == "__main__":
    main()
