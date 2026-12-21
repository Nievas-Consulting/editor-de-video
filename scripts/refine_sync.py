"""Afina los bordes y los desfasajes que encontro sync_offsets.py.

El barrido grueso usa ventanas de 20 s, asi que ubica cada pausa con +-10 s de
error. Aquí se afinan las dos cosas que importan.

BORDES. Cada pausa es un punto de cambio: antes de el, el audio de la pantalla se
parece a la camara con el desfasaje viejo; despues, con el nuevo. Para cada
cuadro se calcula cuanto aporta a una correlacion y a la otra, y el borde es
donde la suma acumulada de la diferencia llega a su maximo. Eso usa TODA la
evidencia de la zona, no una ventana fija, y ademas deja medir la incertidumbre:
se informa el ancho de la meseta donde la respuesta esta al 99,5% del maximo.

DESFASAJES. Se re-miden sobre la envolvente a 5 ms (no a 20) con interpolacion
parabolica, buscando +-0,3 s alrededor del valor grueso. Se hace sobre la
envolvente y no sobre la onda cruda a proposito: los dos microfonos son
distintos, la onda no se parece y la forma del habla si.

DERIVA. Se mide el desfasaje en el primer y el ultimo tercio de cada pedazo. Si
el reloj del telefono y el del grabador corrieran distinto, ahi aparece.
"""
from __future__ import annotations

import argparse
import json
import wave
from pathlib import Path

import numpy as np
from scipy.signal import correlate

HOP = 0.02              # cuadro de envolvente para buscar bordes
HOP_FINO = 0.005        # cuadro de envolvente para medir desfasajes
RANGO_DB = 45.0
MARGEN_FINO = 0.30      # cuanto se busca alrededor del desfasaje grueso
MESETA = 0.995          # fraccion del maximo que todavia cuenta como "empatado"
MESETA_ANCHA = 0.25     # si la meseta pasa esto, se desempata por silencio


def leer(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        x = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
    return x.astype(np.float32) / 32768.0, sr


def envolvente(x: np.ndarray, sr: int, hop: float = HOP) -> np.ndarray:
    h = int(round(sr * hop))
    m = len(x) // h
    rms = np.sqrt((x[: m * h].reshape(m, h).astype(np.float64) ** 2).mean(axis=1) + 1e-12)
    db = 20.0 * np.log10(rms + 1e-9)
    db = np.maximum(db, np.percentile(db, 99) - RANGO_DB)
    return (db - db.mean()) / (db.std() + 1e-9)


def producto(ea: np.ndarray, eb: np.ndarray, lag: int) -> np.ndarray:
    p = np.zeros(len(eb))
    lo, hi = max(0, -lag), min(len(eb), len(ea) - lag)
    if hi > lo:
        p[lo:hi] = eb[lo:hi] * ea[lo + lag : hi + lag]
    return p


def punto_de_cambio(ea, eb, lag_izq, lag_der, desde, hasta, xb=None, sr=None):
    """Cuadro de B donde el desfasaje pasa de izq a der, con su incertidumbre.

    Cuando los dos lados de la pausa caen en silencio, la correlacion no puede
    distinguir donde fue: la meseta se ensancha. Paso el 2026-09-09 con la pausa
    8, meseta de 7 s. Ahi el desempate NO es estadistico, es de oficio: el borde
    va en el punto mas callado de la meseta, que es donde el empalme no se oye y
    donde efectivamente se aprieta pausa."""
    g = producto(ea, eb, lag_izq) - producto(ea, eb, lag_der)
    j0, j1 = int(round(desde / HOP)), int(round(hasta / HOP))
    j0, j1 = max(0, j0), min(len(eb), j1)
    s = np.cumsum(g[j0:j1])
    k = int(np.argmax(s))
    piso = s.min()
    alto = s[k] - piso
    meseta = np.where(s - piso >= MESETA * alto)[0]
    d0, d1 = j0 + int(meseta[0]), j0 + int(meseta[-1])
    elegido, por_silencio = j0 + k, False
    if xb is not None and (d1 - d0) * HOP > MESETA_ANCHA:
        h = int(0.15 * sr)
        niveles = [(float((xb[max(0, j * int(HOP * sr) - h): j * int(HOP * sr) + h] ** 2).mean()), j)
                   for j in range(d0, d1 + 1)]
        elegido, por_silencio = min(niveles)[1], True
    return {
        "t_b": elegido * HOP,
        "t_b_correlacion": (j0 + k) * HOP,
        "por_silencio": por_silencio,
        "meseta_desde": (j0 + int(meseta[0])) * HOP,
        "meseta_hasta": (j0 + int(meseta[-1])) * HOP,
        "altura": float(alto),
    }


def offset_fino(xa, xb, sr, b0, b1, off, margen=MARGEN_FINO):
    """Desfasaje de B[b0:b1] dentro de A, medido sobre la envolvente a 5 ms."""
    sb = xb[int(b0 * sr) : int(b1 * sr)]
    a0 = b0 + off - margen
    sa = xa[int(a0 * sr) : int((b1 + off + margen) * sr)]
    if len(sa) < len(sb) + 2:
        return off, 0.0
    va, vb = envolvente(sa, sr, HOP_FINO), envolvente(sb, sr, HOP_FINO)
    n = len(vb)
    num = correlate(va, vb - vb.mean(), mode="valid")
    c1 = np.concatenate(([0.0], np.cumsum(va)))
    c2 = np.concatenate(([0.0], np.cumsum(va ** 2)))
    s, s2 = c1[n:] - c1[:-n], c2[n:] - c2[:-n]
    c = num / (np.linalg.norm(vb - vb.mean()) * np.sqrt(np.maximum(s2 - s * s / n, 0)) + 1e-9)
    k = int(np.argmax(c))
    sub = 0.0
    if 0 < k < len(c) - 1:                      # interpolacion parabolica
        y0, y1, y2 = c[k - 1], c[k], c[k + 1]
        den = y0 - 2 * y1 + y2
        if abs(den) > 1e-12:
            sub = 0.5 * (y0 - y2) / den
    return a0 - b0 + (k + sub) * HOP_FINO, float(c[k])


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--wav-a", required=True)
    p.add_argument("--wav-b", required=True)
    p.add_argument("--offsets", required=True)
    p.add_argument("--salida", required=True)
    a = p.parse_args()

    xa, sr = leer(Path(a.wav_a))
    xb, _ = leer(Path(a.wav_b))
    ea, eb = envolvente(xa, sr), envolvente(xb, sr)
    d = json.load(open(a.offsets, encoding="utf-8"))
    v = [w for w in d["ventanas"] if w["score"] >= 0.45]

    pasos, prev = [], None
    for w in v:
        if prev is None or abs(w["offset"] - prev) > 0.06:
            pasos.append({"offset": w["offset"], "primer_tb": w["t_b"], "ultimo_tb": w["t_b"]})
        else:
            pasos[-1]["ultimo_tb"] = w["t_b"]
        prev = w["offset"]

    print("pausa      borde B     meseta (incertidumbre)      salto")
    bordes = []
    for k in range(len(pasos) - 1):
        li = int(round(pasos[k]["offset"] / HOP))
        ld = int(round(pasos[k + 1]["offset"] / HOP))
        r = punto_de_cambio(ea, eb, li, ld,
                            pasos[k]["ultimo_tb"] - 2.0, pasos[k + 1]["primer_tb"] + 22.0,
                            xb, sr)
        bordes.append(r)
        ancho = r["meseta_hasta"] - r["meseta_desde"]
        marca = "  <- por silencio" if r["por_silencio"] else ""
        print(f"  {k+1:2d}    {r['t_b']:9.2f}   {r['meseta_desde']:8.2f} -> "
              f"{r['meseta_hasta']:8.2f}  ({ancho:5.2f} s)   "
              f"+{pasos[k+1]['offset']-pasos[k]['offset']:.2f}{marca}")

    limites = [0.0] + [b["t_b"] for b in bordes] + [len(eb) * HOP]
    pedazos = []
    print("\npedazo   B desde -> hasta       dur    offset fino   corr   deriva")
    for k in range(len(pasos)):
        b0, b1 = limites[k], limites[k + 1]
        off, corr = offset_fino(xa, xb, sr, b0 + 0.5, b1 - 0.5, pasos[k]["offset"])
        t3 = (b1 - b0 - 1.0) / 3.0
        o1, c1_ = offset_fino(xa, xb, sr, b0 + 0.5, b0 + 0.5 + t3, off, 0.15)
        o2, c2_ = offset_fino(xa, xb, sr, b1 - 0.5 - t3, b1 - 0.5, off, 0.15)
        deriva = (o2 - o1) if (c1_ > 0.5 and c2_ > 0.5) else None
        pedazos.append({
            "i": k + 1, "b_desde": round(b0, 3), "b_hasta": round(b1, 3),
            "dur": round(b1 - b0, 3), "offset": round(float(off), 4),
            "offset_grueso": pasos[k]["offset"], "corr": round(corr, 3),
            "deriva_ms": None if deriva is None else round(deriva * 1000, 1),
            "a_desde": round(b0 + float(off), 3), "a_hasta": round(b1 + float(off), 3),
        })
        dv = "   n/d" if deriva is None else f"{deriva*1000:+6.1f} ms"
        print(f"  {k+1:2d}   {b0:8.2f} -> {b1:8.2f}  {b1-b0:7.2f}   {off:9.4f}   "
              f"{corr:.3f}  {dv}")

    Path(a.salida).write_text(json.dumps(
        {"pedazos": pedazos, "bordes": bordes,
         "dur_a": d["dur_a"], "dur_b": d["dur_b"]},
        indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    print(f"\nescrito {a.salida}")


if __name__ == "__main__":
    main()
