"""Control independiente del plan de sincronizacion.

No le cree al plan: barre TODA la linea de tiempo del video corto con ventanas
cortas y, para cada una, se pregunta dos cosas distintas.

1. ¿Se parece a la camara en el lugar donde el plan la manda?
2. ¿Hay algun OTRO lugar de la camara donde se parezca claramente mas?

La segunda es la que sirve. Un plan puede dar correlaciones decentes en todos
lados y estar corrido: lo que lo delata es que la ventana calza mejor en otro
lado. Por eso la busqueda es sobre todo el rango de desfasajes posibles, no
sobre los del plan.

Que ventanas NO se juzgan es la decision delicada. La primera version las
descartaba por volumen: si menos del 30% de la ventana pasaba el umbral de habla,
no se juzgaba. Estaba mal, y lo probo el caso ROTO-2 del 2026-09-09: las ventanas
de B 919 a 924 quedaban afuera por "mudas" y sin embargo distinguian de sobra
(+0,94 con el desfasaje correcto contra -0,14 con el equivocado). El verificador
aprobaba un borde corrido 5,6 s.

La regla buena no mide volumen, mide EVIDENCIA: se juzga la ventana si su
envolvente tiene relieve (desviacion en dB suficiente para que haya algo que
reconocer) y si ademas ese relieve se encuentra en algun lado de la camara con
correlacion alta. Una ventana plana no se juzga porque no puede acusar a nadie,
no porque este callada.

Uso:
  python scripts/verify_sync.py --pedazos work/sync/pedazos.json \
         --wav-a work/sync/camara_16k.wav --wav-b work/sync/pantalla_16k.wav
"""
from __future__ import annotations

import argparse
import json
import wave
from pathlib import Path

import numpy as np
from scipy.signal import correlate

HOP = 0.02
RANGO_DB = 45.0
VENTANA = 4.0           # ventanas cortas: una ventana larga tapa un error local
PASO = 1.0
MIN_RELIEVE = 4.0       # dB de desviacion: menos que esto es una ventana plana
MIN_ENCONTRABLE = 0.70  # si no calza en ningun lado, la ventana no prueba nada
CORR_MINIMA = 0.55      # correlacion aceptable en el lugar que dice el plan
TOLERANCIA = 0.15       # segundos: mas que esto de diferencia es estar corrido
VENTAJA = 0.15          # cuanto mejor tiene que ser el otro lugar para acusarlo


def leer(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        x = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
    return x.astype(np.float32) / 32768.0, sr


def envolvente(x: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray]:
    """Devuelve (normalizada para correlacionar, dB crudos para medir relieve)."""
    h = int(round(sr * HOP))
    m = len(x) // h
    rms = np.sqrt((x[: m * h].reshape(m, h).astype(np.float64) ** 2).mean(axis=1) + 1e-12)
    db = 20.0 * np.log10(rms + 1e-9)
    db = np.maximum(db, np.percentile(db, 99) - RANGO_DB)
    return (db - db.mean()) / (db.std() + 1e-9), db


def ncc(largo: np.ndarray, v: np.ndarray) -> np.ndarray:
    w = v - v.mean()
    nw = np.linalg.norm(w)
    if nw < 1e-9:
        return np.zeros(max(1, len(largo) - len(w) + 1))
    num = correlate(largo, w, mode="valid")
    n = len(w)
    c1 = np.concatenate(([0.0], np.cumsum(largo)))
    c2 = np.concatenate(([0.0], np.cumsum(largo ** 2)))
    s, s2 = c1[n:] - c1[:-n], c2[n:] - c2[:-n]
    return num / (nw * np.sqrt(np.maximum(s2 - s * s / n, 0.0)) + 1e-9)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--pedazos", required=True)
    p.add_argument("--wav-a", required=True)
    p.add_argument("--wav-b", required=True)
    p.add_argument("--informe")
    a = p.parse_args()

    xa, sr = leer(Path(a.wav_a))
    xb, _ = leer(Path(a.wav_b))
    ea, _ = envolvente(xa, sr)
    eb, eb_db = envolvente(xb, sr)
    pedazos = json.load(open(a.pedazos, encoding="utf-8"))["pedazos"]

    W = int(round(VENTANA / HOP))
    P = int(round(PASO / HOP))
    lag_max = int(round((len(ea) - len(eb)) * HOP / HOP)) + int(15.0 / HOP)

    hallazgos, juzgadas, planas, no_hallables = [], 0, 0, 0
    peor = None
    for ped in pedazos:
        off = ped["offset"]
        i0, i1 = int(ped["b_desde"] / HOP), int(ped["b_hasta"] / HOP)
        for i in range(i0, max(i0, i1 - W), P):
            v = eb[i : i + W]
            if len(v) < W or eb_db[i : i + W].std() < MIN_RELIEVE:
                planas += 1
                continue
            lo, hi = max(0, i - int(15.0 / HOP)), min(len(ea) - W, i + lag_max)
            c = ncc(ea[lo : hi + W], v)
            k = int(np.argmax(c))
            mejor_off, mejor = (lo + k - i) * HOP, float(c[k])
            if mejor < MIN_ENCONTRABLE:
                no_hallables += 1
                continue
            j = int(round((i * HOP + off) / HOP))
            if j < 0 or j + W > len(ea):
                hallazgos.append({"t_b": i * HOP, "pedazo": ped["i"],
                                  "motivo": "cae fuera de la camara"})
                continue
            w = v - v.mean()
            seg = ea[j : j + W]
            aqui = float(np.dot(w, seg - seg.mean()) /
                         (np.linalg.norm(w) * np.linalg.norm(seg - seg.mean()) + 1e-9))
            juzgadas += 1
            if peor is None or aqui < peor[0]:
                peor = (aqui, i * HOP, ped["i"])
            if aqui < CORR_MINIMA and mejor - aqui > VENTAJA:
                hallazgos.append({
                    "t_b": round(i * HOP, 2), "pedazo": ped["i"],
                    "motivo": "no calza donde dice el plan",
                    "corr_plan": round(aqui, 3), "corr_mejor": round(mejor, 3),
                    "offset_plan": off, "offset_mejor": round(mejor_off, 3),
                    "diferencia": round(mejor_off - off, 3)})
            elif abs(mejor_off - off) > TOLERANCIA and mejor - aqui > VENTAJA:
                hallazgos.append({
                    "t_b": round(i * HOP, 2), "pedazo": ped["i"],
                    "motivo": "calza mejor en otro lado",
                    "corr_plan": round(aqui, 3), "corr_mejor": round(mejor, 3),
                    "offset_plan": off, "offset_mejor": round(mejor_off, 3),
                    "diferencia": round(mejor_off - off, 3)})

    print(f"ventanas juzgadas {juzgadas}   sin relieve {planas}   "
          f"no ubicables {no_hallables}")
    if peor:
        print(f"peor correlacion {peor[0]:.3f} en B {peor[1]:.2f} (pedazo {peor[2]})")
    print(f"hallazgos: {len(hallazgos)}")
    for h in hallazgos[:40]:
        print("  " + json.dumps(h, ensure_ascii=False))
    if len(hallazgos) > 40:
        print(f"  ... y {len(hallazgos)-40} mas")

    veredicto = "APROBADO" if not hallazgos else "RECHAZADO"
    print(f"\n{veredicto}")
    if a.informe:
        Path(a.informe).write_text(json.dumps(
            {"veredicto": veredicto, "juzgadas": juzgadas,
             "sin_relieve": planas, "no_ubicables": no_hallables,
             "peor_correlacion": None if not peor else round(peor[0], 3),
             "hallazgos": hallazgos}, indent=2, ensure_ascii=False,
            default=float), encoding="utf-8")
    raise SystemExit(0 if not hallazgos else 1)


if __name__ == "__main__":
    main()
