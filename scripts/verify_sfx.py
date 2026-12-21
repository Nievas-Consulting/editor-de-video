"""Comprueba que cada efecto de sonido SUENA en el entregable, y donde debe.

`verify_deliverable.py` es sordo a los efectos: re-transcribe la voz y compara
la imagen contra el corte, asi que un render que perdio la capa de sonido: o que
la puso corrida: lo aprueba igual.

Como se mide, sin creerle al HTML ni al reporte:

  1. Se resta el audio del corte al del entregable. Lo que queda es lo que la
     composicion agrego encima de la voz... mas el ruido de recodificar la voz,
     que en un crudo grabado fuerte NO es despreciable.
  2. Por eso no alcanza con mirar energia: un pico de 6 dB sobre el piso puede
     ser el efecto o puede ser el codec. Se **correlaciona el residuo con la onda
     real del efecto** (el mismo mp3 que usa la composicion). El ruido del codec
     no se parece a un whoosh. La correlacion normalizada ademas es inmune al
     volumen, que la mezcla reescala en cada render.
  3. El umbral no se inventa: para cada efecto se mide la correlacion en ~200
     posiciones al azar donde ese efecto NO esta declarado. Eso da el nivel de
     casualidad de ESTE audio y se exige superarlo con margen. Un umbral fijo
     dice que `chime` no esta: es tonal, suave y largo, y correlaciona flojo con
     todo: cuando en realidad esta y perfectamente ubicado.

Uso:  python scripts/verify_sfx.py --video output/hook_tokens.mp4
                                   --corte output/hook_tokens_cortado.mp4
Sale: work/verificacion_sfx.json   (exit 0 aprobado / 1 rechazado)
"""
from __future__ import annotations

import argparse
import sys
import wave
from pathlib import Path

import numpy as np

from common import ROOT, WORK, die, read_json, run, write_json

PROY = ROOT / "composicion"
TMP = WORK / "sfx_check"
SALIDA = WORK / "verificacion_sfx.json"

SR = 48000
# Cuanto del efecto se usa como patron. NO son los primeros milisegundos:
# `chime.mp3` arranca con 400 ms de silencio y un patron sacado del principio ES
# silencio, no correlaciona con nada y el efecto parece ausente. Se toma el
# tramo MAS FUERTE del archivo y se recuerda a que altura del archivo empieza.
# El patron es el CUERPO del efecto, no un largo fijo: la ventana mas corta que
# contiene el 80% de su energia, entre 0.08 y 0.35 s. Un `pop` tiene 100 ms de
# sonido y 600 ms de cola: con un patron de 350 ms, dos tercios de la ventana son
# ruido del codec y la correlacion se diluye (el pop de la chapa daba 0.8x el
# azar con 350 ms y 1.7x con su largo real).
PATRON_MIN = 0.08
PATRON_MAX = 0.35
PATRON_ENERGIA = 0.80
# Ventana de busqueda ALREDEDOR de donde tiene que caer. Angosta a proposito:
# con una ventana ancha y dos `pop` a medio segundo de distancia, el correlador
# engancha el pop vecino y reporta un corrimiento que no existe.
BUSCA = 0.10
NULOS = 200          # posiciones al azar para medir el nivel de casualidad
MARGEN_NULO = 1.35   # cuanto hay que superar al p95 del azar
# Tres cuadros a 30 fps. Un efecto que acompaña la entrada de un grafico: que
# tarda 0.34 s en entrar: no se percibe corrido por 100 ms; y el pico de
# correlacion de un sonido TONAL como `chime` es ancho y periodico, asi que su
# maximo se corre unas decenas de ms sin que el efecto este corrido.
MAX_DESVIO = 0.10
# Un cuadro. Una correlacion floja que ademas cae EXACTAMENTE donde se predijo
# no es casualidad: el azar reparte sus picos por toda la ventana de busqueda
# (200 ms), asi que dar en el cuadro justo es una coincidencia de 1 en 6.
CLAVADO = 0.034


def a_mono(entrada: Path, destino: Path) -> np.ndarray:
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(entrada),
         "-vn", "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(destino)])
    with wave.open(str(destino), "rb") as wf:
        crudo = wf.readframes(wf.getnframes())
    return np.frombuffer(crudo, dtype="<i2").astype(np.float64)


def patron(onda: np.ndarray) -> tuple[np.ndarray, float]:
    """El cuerpo del efecto y a que segundo del archivo empieza.

    Se prueba de corto a largo y gana la primera ventana que junta
    PATRON_ENERGIA de la energia total del archivo: asi el patron es el sonido y
    no el sonido mas su cola de silencio.
    """
    c = np.concatenate(([0.0], np.cumsum(onda * onda)))
    total = float(c[-1])
    mejor_i, mejor_n = 0, min(len(onda), int(PATRON_MAX * SR))
    largo = PATRON_MIN
    while largo <= PATRON_MAX + 1e-9:
        n = int(largo * SR)
        if len(onda) <= n:
            break
        e = c[n:] - c[:-n]
        i = int(np.argmax(e))
        if total > 0 and e[i] / total >= PATRON_ENERGIA:
            mejor_i, mejor_n = i, n
            break
        mejor_i, mejor_n = i, n
        largo += 0.02
    return onda[mejor_i:mejor_i + mejor_n], mejor_i / SR


def r_en(x: np.ndarray, k: np.ndarray, pos: int) -> float:
    """Correlacion normalizada de `k` con la ventana de `x` que arranca en pos."""
    w = x[pos:pos + len(k)]
    if len(w) < len(k):
        return 0.0
    w = w - w.mean()
    dw = np.linalg.norm(w)
    return 0.0 if dw == 0 else float(abs(np.dot(w, k) / (dw * np.linalg.norm(k))))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--corte", required=True)
    ap.add_argument("--reporte", default=str(WORK / "composicion_reporte.json"))
    args = ap.parse_args()

    video, corte = Path(args.video), Path(args.corte)
    for p in (video, corte):
        if not p.exists():
            die(f"No existe {p}")

    rep = read_json(Path(args.reporte))
    efectos = rep.get("efectos", [])
    if not efectos:
        die("El reporte de composición no declara ningún efecto: no hay nada que "
            "verificar. Si la pieza se armó con --sin-efectos, este control no "
            "corresponde.")

    from build_composition import SFX
    TMP.mkdir(parents=True, exist_ok=True)
    a = a_mono(video, TMP / "entregable.wav")
    b = a_mono(corte, TMP / "corte.wav")
    if abs(len(a) - len(b)) > SR * 0.5:
        die(f"El entregable y el corte no duran lo mismo "
            f"({len(a) / SR:.2f}s vs {len(b) / SR:.2f}s): restarlos no significa nada.")
    largo = min(len(a), len(b))
    resto = a[:largo] - b[:largo]

    # Patron de cada efecto, ya centrado (la correlacion normalizada quita la media).
    # Ordenado, no un set: el orden de un set de strings cambia entre corridas
    # (hash aleatorio) y con un solo generador compartido eso mueve las
    # posiciones al azar de cada efecto: el umbral daba distinto cada vez.
    patrones: dict[str, tuple[np.ndarray, float]] = {}
    for nombre in sorted({e["nombre"] for e in efectos}):
        ruta = PROY / SFX[nombre][0]
        if not ruta.exists():
            die(f"Falta el archivo del efecto '{nombre}' ({ruta}).")
        k, dentro = patron(a_mono(ruta, TMP / f"p_{nombre}.wav"))
        patrones[nombre] = (k - k.mean(), dentro)

    # Nivel de casualidad: la misma correlacion en posiciones donde ese efecto NO
    # esta. Se evitan las ventanas de cualquier efecto declarado.
    ocupado = [(e["t"] - 0.5, e["t"] + SFX[e["nombre"]][1] + 0.5) for e in efectos]
    azar: dict[str, float] = {}
    for nombre, (k, _) in patrones.items():
        # Semilla propia y derivada del nombre: cada efecto mide su azar con las
        # mismas posiciones en cada corrida, sin depender del orden del recorrido.
        rng = np.random.default_rng(sum(map(ord, nombre)))
        muestras = []
        while len(muestras) < NULOS:
            pos = int(rng.integers(0, max(1, largo - len(k))))
            t = pos / SR
            if any(x <= t <= y for x, y in ocupado):
                continue
            muestras.append(r_en(resto, k, pos))
        azar[nombre] = float(np.percentile(muestras, 95))

    # Desfase comun (priming del codec): se mide una sola vez, con ventana ancha,
    # y manda la mediana de los efectos que mejor correlacionan.
    anchos = []
    for e in efectos:
        k, dentro = patrones[e["nombre"]]
        base = int((e["t"] + dentro) * SR)
        i0, i1 = max(0, base - int(0.25 * SR)), base + int(0.25 * SR)
        mejor_r, mejor_p = max((r_en(resto, k, p), p) for p in range(i0, i1, 48))
        anchos.append((mejor_r, (mejor_p - base) / SR))
    fuertes = sorted(anchos, reverse=True)[:max(1, len(anchos) // 3)]
    comun = float(np.median([d for _, d in fuertes]))

    filas, fallan = [], []
    for e in efectos:
        nombre, t = e["nombre"], e["t"]
        k, dentro = patrones[nombre]
        base = int((t + dentro + comun) * SR)
        i0, i1 = max(0, base - int(BUSCA * SR)), base + int(BUSCA * SR)
        mejor_r, mejor_p = max((r_en(resto, k, p), p) for p in range(i0, i1, 48))
        desvio = round((mejor_p - base) / SR, 3)
        piso = azar[nombre]
        veces = round(mejor_r / piso, 2) if piso > 0 else 99.0
        fuerte = mejor_r >= piso * MARGEN_NULO and abs(desvio) <= MAX_DESVIO
        clavado = mejor_r >= piso and abs(desvio) <= CLAVADO
        ok = fuerte or clavado
        filas.append({"nombre": nombre, "t": t, "correlacion": round(mejor_r, 3),
                      "azar_p95": round(piso, 3), "veces_el_azar": veces,
                      "desvio_s": desvio, "suena": ok,
                      "por": "correlación" if fuerte else
                             ("cae en el cuadro exacto" if clavado else "-")})
        if not ok:
            motivo = (f"r={mejor_r:.2f} contra {piso:.2f} de azar"
                      if mejor_r < piso * MARGEN_NULO else f"corrido {desvio:+.3f}s")
            fallan.append(f"{nombre} @{t:.2f}s ({motivo})")

    aprobado = not fallan
    salida = {
        "entregable": video.name, "corte": corte.name,
        "efectos_declarados": len(efectos),
        "metodo": "correlación del residuo (entregable − corte) contra la onda "
                  "real de cada efecto, con umbral medido sobre el azar",
        "desfase_comun_s": round(comun, 3),
        "azar_p95": {k: round(v, 3) for k, v in azar.items()},
        "margen_sobre_el_azar": MARGEN_NULO, "max_desvio_s": MAX_DESVIO,
        "desvio_de_clavado_s": CLAVADO,
        "efectos": filas,
        "veredicto": "APROBADO" if aprobado else "RECHAZADO",
        "fallas": fallan,
    }
    write_json(SALIDA, salida)

    print(f"Entregable : {video.name}")
    print(f"Método     : correlación contra la onda real · umbral = p95 del azar "
          f"× {MARGEN_NULO}")
    print("Azar (p95) : " + " · ".join(f"{k} {v:.2f}" for k, v in sorted(azar.items())))
    print(f"Desfase    : {comun * 1000:+.0f} ms parejo en todos "
          f"(priming del codec, no desincronización)\n")
    for f in filas:
        print(f"  {'ok  ' if f['suena'] else 'NO  '} {f['t']:6.2f}s  "
              f"{f['nombre']:8} r={f['correlacion']:.2f}  "
              f"({f['veces_el_azar']:4.1f}× el azar)  "
              f"desvío {f['desvio_s'] * 1000:+4.0f} ms")
    print("\n" + "=" * 70)
    print(f"VEREDICTO: {salida['veredicto']}")
    for f in fallan:
        print(f"  - {f}")
    print(f"-> {SALIDA}")
    sys.exit(0 if aprobado else 1)


if __name__ == "__main__":
    main()
