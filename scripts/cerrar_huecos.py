"""Saca el aire muerto de adentro de los segmentos, con dos frenos.

Por que no se usa el --hueco de plan_frases.py: ese mide el aire con el reloj
del ASR, y el reloj del ASR miente. Aquí el aire se mide en el AUDIO
(speech_map) y ademas se exige que no haya ninguna palabra transcrita adentro,
que son dos evidencias distintas de que no se pierde nada.

El hueco se parte antes de juzgarlo, en lo CONGELADO y lo VIVO. Congelado es
donde la grabacion de pantalla estaba en pausa: ahi no hay imagen nueva ni audio,
literalmente no pasa nada, y se saca siempre. El freno de movimiento se le aplica
solo a la parte viva. Sin esa division el freno protegia justo los huecos que hay
que sacar: un congelado de 12,7 s quedaba entero porque 1,7 s despues de reanudar
cambiaba de slide (2026-09-09).

FRENO 1, el que este material necesita y un reel no. En un reel el silencio es
aire muerto. En una grabacion de pantalla el silencio muchas veces es el momento
en que hace algo: mueve el mouse, escribe, espera que cargue. Si se saca ese
silencio, la pantalla pega un salto y se rompe la demostracion. Por eso cada
hueco se consulta contra la senal de movimiento de la pantalla (screen_motion.py)
y, si la pantalla se mueve, el hueco se deja entero.

FRENO 2. Nunca se corta pegado al habla: quedan `--aire` segundos de cada lado,
y el hueco tiene que ser mas largo que `--minimo` mas ese aire para que valga la
pena tocarlo.

Uso:
  python scripts/cerrar_huecos.py --plan work/sync/plan-b.json \
         --audio work/sync/camara_16k.wav --words work/sync/words-camara.json \
         --movimiento work/sync/movimiento.json --salida work/sync/plan.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

import sys
sys.path.insert(0, str(Path(__file__).parent))
from speech_map import mapa_habla


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--plan", required=True)
    p.add_argument("--audio", required=True)
    p.add_argument("--words", required=True)
    p.add_argument("--movimiento", required=True)
    p.add_argument("--salida", required=True)
    p.add_argument("--minimo", type=float, default=1.0,
                   help="silencio a partir del cual se saca aire")
    p.add_argument("--aire", type=float, default=0.25,
                   help="silencio que se le respeta a cada lado del corte")
    p.add_argument("--mov", type=float, default=0.5,
                   help="movimiento de pantalla que alcanza para NO tocar el hueco")
    p.add_argument("--margen-mov", type=float, default=0.4,
                   help="cuanto se mira alrededor del hueco buscando movimiento")
    p.add_argument("--pedazos", default=None,
                   help="pedazos del sincronizado. Sirve para tapar el instante en que "
                        "la pantalla REANUDA: ahi la imagen pega un salto enorme (188 de "
                        "movimiento medido el 2026-09-09) porque cambio de slide mientras "
                        "estaba en pausa. Ese salto no es alguien haciendo algo en "
                        "pantalla, es el empalme, y sin taparlo el freno protege "
                        "justamente los huecos que hay que sacar")
    p.add_argument("--tapa-reanudacion", type=float, default=0.6,
                   help="segundos tapados a cada lado de una reanudacion")
    a = p.parse_args()

    plan = json.load(open(a.plan, encoding="utf-8"))
    words = json.load(open(a.words, encoding="utf-8"))
    mv = json.load(open(a.movimiento, encoding="utf-8"))
    mov, fps_m = np.array(mv["movimiento"]), mv["fps"]
    reanudaciones = []
    if a.pedazos:
        ped = json.load(open(a.pedazos, encoding="utf-8"))["pedazos"]
        reanudaciones = [q["b_desde"] + q["offset"] for q in ped[1:]]
        for t in reanudaciones:
            i0 = max(0, int((t - a.tapa_reanudacion) * fps_m))
            i1 = min(len(mov), int((t + a.tapa_reanudacion) * fps_m) + 1)
            mov[i0:i1] = 0.0
    tramos, umbral = mapa_habla(Path(a.audio))

    def hay_palabra(x, y):
        return any(w["end"] > x + 0.05 and w["start"] < y - 0.05 for w in words)

    def movimiento(x, y):
        i0 = max(0, int((x - a.margen_mov) * fps_m))
        i1 = min(len(mov), int((y + a.margen_mov) * fps_m) + 1)
        return float(mov[i0:i1].max()) if i1 > i0 else 0.0

    # zonas congeladas: lo que en la linea del largo no cubre ningun pedazo
    congelado = []
    if a.pedazos:
        cob = sorted((q["b_desde"] + q["offset"], q["b_hasta"] + q["offset"])
                     for q in ped)
        cur = 0.0
        for x, y in cob:
            if x > cur:
                congelado.append((cur, x))
            cur = max(cur, y)
        congelado.append((cur, 10 ** 9))

    def partes(x, y):
        """Parte [x,y] en tramos (desde, hasta, esta_congelado)."""
        cortes = sorted({x, y} | {p for c in congelado for p in c if x < p < y})
        out = []
        for i in range(len(cortes) - 1):
            a0, a1 = cortes[i], cortes[i + 1]
            med = (a0 + a1) / 2
            out.append((a0, a1, any(c0 <= med < c1 for c0, c1 in congelado)))
        return out

    nuevos, avisos, frenados, sacado, sacado_cong = [], [], [], 0.0, 0.0
    for s in plan["segmentos"]:
        cortes = []                     # (desde, hasta) que se sacan del segmento
        habla = [(max(x, s["ini"]), min(y, s["fin"]))
                 for x, y in tramos if y > s["ini"] and x < s["fin"]]
        habla.sort()
        cur = s["ini"]
        huecos = []
        for x, y in habla:
            if x - cur > 0.01:
                huecos.append((cur, x))
            cur = max(cur, y)
        if s["fin"] - cur > 0.01:
            huecos.append((cur, s["fin"]))

        for x0, y0 in huecos:
          for x, y, esta_cong in partes(x0, y0):
            if y - x < a.minimo + 2 * a.aire:
                continue
            # La pregunta es por lo que se CORTA, no por el hueco entero: el
            # reloj del ASR estira la ultima palabra hacia adentro del silencio,
            # y preguntar por el hueco completo frenaba huecos de 2 s porque un
            # "ahi." terminaba, segun el ASR, despues de que el audio ya callaba.
            if hay_palabra(x + a.aire, y - a.aire):
                continue
            if esta_cong:                     # pantalla en pausa: no hay nada que cuidar
                sacado_cong += y - x - 2 * a.aire
                cortes.append((x + a.aire, y - a.aire))
                continue
            m = movimiento(x, y)
            if m > a.mov:
                frenados.append({"desde": round(x, 2), "hasta": round(y, 2),
                                 "dur": round(y - x, 2), "movimiento": round(m, 2)})
                continue
            cortes.append((x + a.aire, y - a.aire))

        if not cortes:
            nuevos.append(dict(s))
            continue
        piezas, cur = [], s["ini"]
        for c0, c1 in cortes:
            piezas.append((cur, c0))
            sacado += c1 - c0
            cur = c1
        piezas.append((cur, s["fin"]))
        avisos.append(f"segmento {s['n']} partido en {len(piezas)} por "
                      f"{len(cortes)} hueco(s) de aire muerto medido en el audio")
        for i0, i1 in piezas:
            if i1 - i0 > 0.05:
                nuevos.append({"n": 0, "ini": round(i0, 3), "fin": round(i1, 3),
                               "duracion": round(i1 - i0, 3), "nuevo_ini": 0.0,
                               "lineas": 0, "texto": ""})

    t = 0.0
    for i, s in enumerate(nuevos, 1):
        s["n"] = i
        s["nuevo_ini"] = round(t, 3)
        s["duracion"] = round(s["fin"] - s["ini"], 3)
        pal = [w["text"] for w in words
               if s["ini"] <= (w["start"] + w["end"]) / 2.0 < s["fin"]]
        s["texto"] = " ".join(pal)
        s["lineas"] = max(1, s["lineas"])
        t += s["duracion"]

    plan["segmentos"] = nuevos
    plan["resumen"]["segmentos"] = len(nuevos)
    plan["resumen"]["cortes"] = len(nuevos) - 1
    plan["resumen"]["duracion_final_s"] = round(t, 3)
    plan["resumen"]["aire_muerto_sacado_s"] = round(sacado, 2)
    plan["resumen"]["pantalla_congelada_sacada_s"] = round(sacado_cong, 2)
    plan["resumen"]["huecos_frenados_por_movimiento"] = len(frenados)
    plan.setdefault("avisos", []).extend(avisos)
    plan["huecos_frenados"] = frenados
    plan["parametros"]["cerrar_huecos"] = {
        "minimo": a.minimo, "aire": a.aire, "mov": a.mov,
        "umbral_habla_db": round(umbral, 2)}
    Path(a.salida).write_text(json.dumps(plan, indent=2, ensure_ascii=False),
                              encoding="utf-8")

    if reanudaciones:
        print(f"reanudaciones tapadas: {len(reanudaciones)}")
    print(f"aire muerto sacado: {sacado:.2f}s   "
          f"(de eso, pantalla congelada {sacado_cong:.2f}s)")
    print(f"huecos frenados porque la pantalla se movia: {len(frenados)}")
    for f in frenados:
        print(f"   camara {f['desde']:8.2f} -> {f['hasta']:8.2f}  ({f['dur']:5.2f}s)"
              f"   movimiento {f['movimiento']:6.2f}")
    print(f"\nsegmentos {len(plan['segmentos'])}   duracion final {t:.2f}s")
    print(f"-> {a.salida}")


if __name__ == "__main__":
    main()
