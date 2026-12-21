"""Encuentra el desfasaje entre dos grabaciones del mismo momento.

Existe para el caso "me grabe con la camara y aparte grabe la pantalla, y a la
pantalla le fui poniendo PAUSA". La pantalla no es una copia corrida de la
camara: es la camara con pedazos arrancados del medio, asi que NO hay un
desfasaje unico. Cada pedazo tiene el suyo, y crece con cada pausa.

Alinea por la ENVOLVENTE DE ENERGIA, nunca por la transcripcion. Los relojes de
palabra del ASR se equivocan hasta 0,7 s (medido en este proyecto), que son 21
cuadros a 30 fps. La energia no depende de que el ASR entienda: es la forma del
habla, y sobrevive a que un audio sea del microfono del telefono y el otro del
sistema, porque se compara en dB normalizados y no la onda cruda.

Uso:
  python scripts/sync_offsets.py --a input/camara.MOV --b input/pantalla.mp4 \
         --wav-a work/sync/camara_16k.wav --wav-b work/sync/pantalla_16k.wav \
         --salida work/sync/offsets.json
"""
from __future__ import annotations

import argparse
import json
import wave
from pathlib import Path

import numpy as np
from scipy.signal import correlate

HOP = 0.02              # 20 ms por cuadro de envolvente
RANGO_DB = 45.0         # cuanto por debajo del p99 se aplasta a piso
VENTANA = 20.0          # segundos de ventana para el barrido grueso
PASO = 2.0              # cada cuanto se toma una ventana
MIN_SCORE = 0.45        # correlacion normalizada minima para creerle a una ventana
MIN_HABLA = 0.35        # fraccion de la ventana que tiene que tener habla


def envolvente(path: Path) -> np.ndarray:
    """RMS en dB por cuadro de 20 ms, aplastada al piso y normalizada."""
    with wave.open(str(path), "rb") as wf:
        if wf.getsampwidth() != 2 or wf.getnchannels() != 1:
            raise SystemExit(f"{path}: se esperaba PCM 16 bits mono")
        sr = wf.getframerate()
        x = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
    x = x.astype(np.float32) / 32768.0
    h = int(round(sr * HOP))
    m = len(x) // h
    rms = np.sqrt((x[: m * h].reshape(m, h) ** 2).mean(axis=1) + 1e-12)
    db = 20.0 * np.log10(rms + 1e-9)
    piso = np.percentile(db, 99) - RANGO_DB
    db = np.maximum(db, piso)
    return (db - db.mean()) / (db.std() + 1e-9)


def ncc(largo: np.ndarray, ventana: np.ndarray) -> np.ndarray:
    """Correlacion normalizada de `ventana` en cada posicion de `largo`."""
    w = ventana - ventana.mean()
    nw = np.linalg.norm(w)
    if nw < 1e-9:
        return np.zeros(len(largo) - len(w) + 1)
    num = correlate(largo, w, mode="valid")
    n = len(w)
    c1 = np.concatenate(([0.0], np.cumsum(largo)))
    c2 = np.concatenate(([0.0], np.cumsum(largo ** 2)))
    s = c1[n:] - c1[:-n]
    s2 = c2[n:] - c2[:-n]
    var = np.maximum(s2 - s * s / n, 0.0)
    return num / (nw * np.sqrt(var) + 1e-9)


def barrido(ea: np.ndarray, eb: np.ndarray, lag_min: int, lag_max: int) -> list[dict]:
    """Para cada ventana de B, donde cae dentro de A. lag = indice_A - indice_B."""
    W = int(round(VENTANA / HOP))
    P = int(round(PASO / HOP))
    umbral_habla = np.percentile(eb, 60)
    out = []
    for i in range(0, len(eb) - W, P):
        v = eb[i : i + W]
        if (v > umbral_habla).mean() < MIN_HABLA:
            continue                      # ventana casi muda: no dice nada
        lo = max(0, i + lag_min)
        hi = min(len(ea) - W, i + lag_max)
        if hi <= lo:
            continue
        c = ncc(ea[lo : hi + W], v)
        k = int(np.argmax(c))
        score = float(c[k])
        # segundo pico, lejos del primero: mide si la respuesta es ambigua
        m = c.copy()
        m[max(0, k - W // 2) : k + W // 2] = -1
        segundo = float(m.max()) if len(m) else -1.0
        out.append(
            {
                "t_b": i * HOP,
                "lag": (lo + k - i),
                "offset": (lo + k - i) * HOP,
                "score": score,
                "margen": score - segundo,
            }
        )
    return out


def tramos(v: list[dict], tol: float, min_ventanas: int) -> list[dict]:
    """Agrupa ventanas consecutivas con el mismo desfasaje (dentro de `tol`)."""
    grupos: list[list[dict]] = []
    for w in v:
        if grupos and abs(w["offset"] - np.median([g["offset"] for g in grupos[-1]])) <= tol:
            grupos[-1].append(w)
        else:
            grupos.append([w])
    return [
        {
            "desde_b": g[0]["t_b"],
            "hasta_b": g[-1]["t_b"] + VENTANA,
            "offset": float(np.median([x["offset"] for x in g])),
            "ventanas": len(g),
            "score_min": float(min(x["score"] for x in g)),
        }
        for g in grupos
        if len(g) >= min_ventanas
    ]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--wav-a", required=True, help="el largo (camara)")
    p.add_argument("--wav-b", required=True, help="el corto (pantalla)")
    p.add_argument("--salida", required=True)
    p.add_argument("--lag-min", type=float, default=-10.0)
    p.add_argument("--lag-max", type=float, default=None)
    a = p.parse_args()

    ea, eb = envolvente(Path(a.wav_a)), envolvente(Path(a.wav_b))
    dur_a, dur_b = len(ea) * HOP, len(eb) * HOP
    lag_max = a.lag_max if a.lag_max is not None else (dur_a - dur_b) + 10.0
    print(f"A {dur_a:.2f}s   B {dur_b:.2f}s   diferencia {dur_a - dur_b:.2f}s")
    print(f"buscando desfasaje entre {a.lag_min:.1f}s y {lag_max:.1f}s")

    v = barrido(ea, eb, int(round(a.lag_min / HOP)), int(round(lag_max / HOP)))
    buenas = [w for w in v if w["score"] >= MIN_SCORE]
    print(f"{len(v)} ventanas medidas, {len(buenas)} con correlacion >= {MIN_SCORE}")
    if buenas:
        print(f"score  min {min(w['score'] for w in buenas):.3f}  "
              f"mediana {np.median([w['score'] for w in buenas]):.3f}")

    tr = tramos(buenas, tol=0.30, min_ventanas=2)
    print(f"\n{len(tr)} tramos:")
    for i, t in enumerate(tr):
        print(f"  {i+1}. B {t['desde_b']:8.2f} -> {t['hasta_b']:8.2f}   "
              f"offset {t['offset']:8.3f}   ventanas {t['ventanas']:3d}  "
              f"score_min {t['score_min']:.3f}")

    Path(a.salida).write_text(
        json.dumps({"dur_a": dur_a, "dur_b": dur_b, "ventanas": v, "tramos": tr},
                   indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nescrito {a.salida}")


if __name__ == "__main__":
    main()
