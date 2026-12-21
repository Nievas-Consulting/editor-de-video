"""Extrae el audio del crudo en mono 16 kHz PCM, listo para transcribir.

16 kHz mono es lo que quieren los ASR (AssemblyAI incluido): mas chico,
sin perdida util para voz, y evita que el servicio remuestree por su cuenta.

Uso:  python scripts/extract_audio.py [ruta_video]
Sale: work/audio/audio_16k_mono.wav
"""
from __future__ import annotations

import sys
from pathlib import Path

from common import WORK, ffprobe, find_source, run

OUT = WORK / "audio" / "audio_16k_mono.wav"


def extract(src: Path, dst: Path = OUT) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(src),
        "-vn",                     # sin video
        "-ac", "1",                # mono
        "-ar", "16000",            # 16 kHz
        "-c:a", "pcm_s16le",       # WAV sin comprimir
        str(dst),
    ])
    return dst


def main() -> None:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else find_source()
    print(f"Extrayendo audio de {src.name} ...")
    dst = extract(src)
    meta = ffprobe(dst)
    a = next(s for s in meta["streams"] if s["codec_type"] == "audio")
    print(f"-> {dst}")
    print(f"   {a['codec_name']} {a['sample_rate']} Hz, {a['channels']} canal(es), "
          f"{float(meta['format']['duration']):.2f} s, "
          f"{int(meta['format']['size']) / 1024**2:.1f} MB")


if __name__ == "__main__":
    main()
