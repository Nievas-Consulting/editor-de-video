"""Ubica los bordes de las pausas con las PALABRAS de los dos audios.

Por que existe, y por que no alcanzaba con la energia
-----------------------------------------------------
`refine_sync.py` busca cada pausa como un punto de cambio en la correlacion de
la envolvente. Eso funciona cuando hay habla de los dos lados del corte, y falla
justo donde no la hay. El 2026-09-09, en la pausa 4, puso el borde en 402,84
cuando el habla seguia hasta 403,60: la frase "en el mismo lugar hace 3 meses"
SI esta en el audio de la pantalla, y el detector la habia dejado del lado
equivocado. Peor: dio una meseta angosta (0,08 s), o sea que se declaro seguro.
`verify_sync.py` tampoco lo vio, porque esa zona es casi toda silencio y sus
ventanas quedan descartadas por falta de relieve.

La evidencia que si distingue son las palabras. Cada palabra de la pantalla que
aparece igual en la camara dice, ella sola, cuanto esta corrida. Entre la ultima
palabra de un pedazo y la primera del siguiente esta la pausa, y ahi adentro el
borde va donde los DOS audios estan callados.

Lo dijo el creador y resulto ser el dato que faltaba: "cuando pongo pausa no hablo,
solo pongo pausa para analizar las slides".
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
import wave
from difflib import SequenceMatcher
from pathlib import Path

import numpy as np

TOL = 0.35          # cuanto puede alejarse una palabra del offset de su pedazo
VENTANA_SIL = 0.30  # ventana para medir "que tan callado" esta un momento


def norm(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]", "", t)


def energia(path: Path):
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        x = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
    return (x.astype(np.float64) / 32768.0) ** 2, sr


def nivel(pot, sr, t, ventana=VENTANA_SIL):
    i0, i1 = int((t - ventana / 2) * sr), int((t + ventana / 2) * sr)
    i0, i1 = max(0, i0), min(len(pot), i1)
    return float(pot[i0:i1].mean()) if i1 > i0 else 1.0


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--words-a", required=True, help="palabras del largo (camara)")
    p.add_argument("--words-b", required=True, help="palabras del corto (pantalla)")
    p.add_argument("--wav-a", required=True)
    p.add_argument("--wav-b", required=True)
    p.add_argument("--pedazos", required=True, help="pedazos.json de refine_sync")
    p.add_argument("--salida", required=True)
    a = p.parse_args()

    cam = json.load(open(a.words_a, encoding="utf-8"))
    pan = json.load(open(a.words_b, encoding="utf-8"))
    ped = json.load(open(a.pedazos, encoding="utf-8"))
    offs = [q["offset"] for q in ped["pedazos"]]

    tc, tp = [norm(w["text"]) for w in cam], [norm(w["text"]) for w in pan]
    pares = []
    for b in SequenceMatcher(None, tp, tc, autojunk=False).get_matching_blocks():
        for k in range(b.size):
            j, i = b.a + k, b.b + k
            pares.append((pan[j]["start"], pan[j]["end"],
                          cam[i]["start"] - pan[j]["start"], pan[j]["text"]))
    print(f"{len(pares)} palabras emparejadas de {len(pan)}")

    # dos pasadas: asignar palabra -> pedazo, y recalcular el offset de cada uno
    for vuelta in range(2):
        asig = []
        for t0, t1, off, txt in pares:
            d = [abs(off - o) for o in offs]
            k = int(np.argmin(d))
            asig.append(k if d[k] <= TOL else -1)
        nuevos = []
        for k in range(len(offs)):
            v = [pares[i][2] for i in range(len(pares)) if asig[i] == k]
            nuevos.append(float(np.median(v)) if v else offs[k])
        offs = nuevos
    sueltas = sum(1 for x in asig if x < 0)
    print(f"palabras que no caen en ningun pedazo: {sueltas}")
    for k, o in enumerate(offs):
        n = sum(1 for x in asig if x == k)
        print(f"   pedazo {k+1:2d}  offset {o:8.3f}   {n:4d} palabras")

    pa, sr = energia(Path(a.wav_a))
    pb, _ = energia(Path(a.wav_b))

    limites, informe = [0.0], []
    for k in range(len(offs) - 1):
        izq = [i for i in range(len(pares)) if asig[i] == k]
        der = [i for i in range(len(pares)) if asig[i] == k + 1]
        if not izq or not der:
            raise SystemExit(f"pedazo {k+1} o {k+2} sin palabras: no se puede ubicar")
        fin_izq = max(pares[i][1] for i in izq)        # ultima palabra del pedazo k
        ini_der = min(pares[i][0] for i in der)        # primera del k+1
        if ini_der <= fin_izq:
            raise SystemExit(f"borde {k+1}: las palabras se pisan "
                             f"({fin_izq:.2f} > {ini_der:.2f})")
        # dentro de ese rango, el punto mas callado en los DOS audios
        cand = np.arange(fin_izq + 0.08, ini_der - 0.08, 0.01)
        if len(cand) == 0:
            cand = np.array([(fin_izq + ini_der) / 2.0])
        puntaje = [nivel(pb, sr, t) + nivel(pa, sr, t + offs[k])
                   + nivel(pa, sr, t + offs[k + 1]) for t in cand]
        t = float(cand[int(np.argmin(puntaje))])
        limites.append(t)
        informe.append({"borde": k + 1, "t_b": round(t, 3),
                        "ultima_palabra_izq": round(fin_izq, 3),
                        "primera_palabra_der": round(ini_der, 3),
                        "rango": round(ini_der - fin_izq, 3)})
        print(f"  pausa {k+1:2d}: borde {t:8.2f}   entre la ultima palabra "
              f"({fin_izq:7.2f}) y la primera ({ini_der:7.2f})   "
              f"margen {ini_der-fin_izq:5.2f}s")
    limites.append(ped["dur_b"])

    pedazos = []
    for k in range(len(offs)):
        pedazos.append({"i": k + 1, "b_desde": round(limites[k], 3),
                        "b_hasta": round(limites[k + 1], 3),
                        "dur": round(limites[k + 1] - limites[k], 3),
                        "offset": round(offs[k], 4),
                        "a_desde": round(limites[k] + offs[k], 3),
                        "a_hasta": round(limites[k + 1] + offs[k], 3)})
    Path(a.salida).write_text(json.dumps(
        {"pedazos": pedazos, "bordes": informe,
         "dur_a": ped["dur_a"], "dur_b": ped["dur_b"],
         "palabras_emparejadas": len(pares), "palabras_sueltas": sueltas},
        indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n-> {a.salida}")


if __name__ == "__main__":
    main()
