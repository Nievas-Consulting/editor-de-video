"""Vuelve a transcribir un tramo suelto de un crudo (o de un cortado) y muestra las palabras con su
segundo en el archivo original. El ASR sobre un tramo corto da tiempos buenos y oye las palabras
que el del crudo entero comprime o inventa (lote 0928).

Uso: python scripts/transcribir_tramo.py <wav o mp4> <desde_s> <hasta_s>
"""
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import transcribe  # noqa: E402

fuente, a, b = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
with tempfile.TemporaryDirectory() as t:
    wav = Path(t) / "tramo.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a), "-to", str(b), "-i", fuente,
                    "-ac", "1", "-ar", "16000", str(wav)], check=True)
    r = transcribe.transcribir(wav)
for w in r["words"]:
    print(f"{a + w['start'] / 1000:8.2f}-{a + w['end'] / 1000:8.2f}  {w['text']}")
