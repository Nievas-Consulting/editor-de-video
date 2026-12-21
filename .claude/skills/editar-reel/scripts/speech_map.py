"""Mapa de habla y silencio leido del AUDIO, no de la transcripcion.

Existe porque el ASR miente por omision: cuando alguien se traba, AssemblyAI
colapsa el intento fallido dentro de una palabra larguisima o directamente no lo
transcribe. Un verificador que solo mira texto es ciego a eso.

Calcula RMS en ventanas cortas, fija el umbral en relacion al piso de ruido real
del archivo (percentil bajo de la energia), y devuelve los tramos de habla.

Uso:  python scripts/speech_map.py [--desde 243] [--hasta 250] [--audio ...]
Como libreria:  from speech_map import mapa_habla, tramos_en
"""
from __future__ import annotations

import argparse
import array
import math
import wave
from pathlib import Path

from common import WORK, die

AUDIO = WORK / "audio" / "audio_16k_mono.wav"
VENTANA = 0.02          # 20 ms
MIN_HABLA = 0.10        # tramos de habla mas cortos se descartan (chasquidos)
MIN_SILENCIO = 0.09     # silencios mas cortos no cortan (oclusivas de "p", "t", "k")
# El umbral se fija contra el PICO, no contra el piso: este audio tiene silencio
# digital real (-120 dB), asi que "piso + margen" daria un umbral absurdo que
# marca todo como habla.
RANGO_DB = 22.0         # cuanto por debajo del p99 deja de ser habla


def envolvente(path: Path, ventana: float = VENTANA) -> tuple[list[float], float]:
    """RMS en dB por ventana. Devuelve (valores, segundos_por_ventana)."""
    with wave.open(str(path), "rb") as wf:
        if wf.getsampwidth() != 2:
            die(f"{path}: se esperaba PCM de 16 bits")
        sr, canales = wf.getframerate(), wf.getnchannels()
        crudo = wf.readframes(wf.getnframes())

    muestras = array.array("h")
    muestras.frombytes(crudo)
    if canales > 1:
        muestras = array.array("h", muestras[::canales])

    n = max(1, int(sr * ventana))
    vals = []
    for i in range(0, len(muestras) - n + 1, n):
        trozo = muestras[i:i + n]
        suma = sum(float(s) * s for s in trozo)
        rms = math.sqrt(suma / n)
        vals.append(20.0 * math.log10(rms / 32768.0) if rms > 0 else -120.0)
    return vals, n / sr


def umbral_de(vals: list[float], rango: float = RANGO_DB) -> float:
    """Umbral relativo al p99 (pico robusto a chasquidos)."""
    orden = sorted(vals)
    pico = orden[int(len(orden) * 0.99)]
    return pico - rango


def mapa_habla(path: Path = AUDIO, rango: float = RANGO_DB,
               umbral: float | None = None) -> tuple[list[tuple[float, float]], float]:
    """Tramos (inicio, fin) donde hay habla. Devuelve (tramos, umbral_db)."""
    vals, paso = envolvente(path)
    if umbral is None:
        umbral = umbral_de(vals, rango)

    activo = [v >= umbral for v in vals]

    # Rellena silencios cortisimos: una "t" o una "p" no es una pausa.
    huecos = int(MIN_SILENCIO / paso)
    i = 0
    while i < len(activo):
        if not activo[i]:
            j = i
            while j < len(activo) and not activo[j]:
                j += 1
            if i > 0 and j < len(activo) and (j - i) <= huecos:
                for k in range(i, j):
                    activo[k] = True
            i = j
        else:
            i += 1

    tramos, ini = [], None
    for i, a in enumerate(activo):
        if a and ini is None:
            ini = i
        elif not a and ini is not None:
            if (i - ini) * paso >= MIN_HABLA:
                tramos.append((round(ini * paso, 3), round(i * paso, 3)))
            ini = None
    if ini is not None:
        tramos.append((round(ini * paso, 3), round(len(activo) * paso, 3)))
    return tramos, umbral


def tramos_en(tramos: list[tuple[float, float]], desde: float, hasta: float):
    """Tramos de habla que se solapan con [desde, hasta]."""
    return [(a, b) for a, b in tramos if b > desde and a < hasta]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", default=str(AUDIO))
    ap.add_argument("--desde", type=float, default=0.0)
    ap.add_argument("--hasta", type=float)
    ap.add_argument("--rango", type=float, default=RANGO_DB)
    args = ap.parse_args()

    tramos, umbral = mapa_habla(Path(args.audio), rango=args.rango)
    hasta = args.hasta if args.hasta is not None else (tramos[-1][1] if tramos else 0)
    print(f"Umbral de habla: {umbral:.1f} dB · {len(tramos)} tramos en todo el audio")
    print(f"Rango {args.desde:.2f}s → {hasta:.2f}s\n")
    prev = None
    for a, b in tramos_en(tramos, args.desde, hasta):
        sil = f"   (silencio {a - prev:.3f}s)" if prev is not None else ""
        print(f"  habla {a:8.3f} → {b:8.3f}   dur {b - a:5.3f}s{sil}")
        prev = b


if __name__ == "__main__":
    main()
