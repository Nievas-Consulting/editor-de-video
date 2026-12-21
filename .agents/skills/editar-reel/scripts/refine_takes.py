"""Limpia las trabas que quedaron DENTRO de una toma elegida.

El selector elige el mejor tramo, pero un tramo puede tener adentro un arranque
fallido: se traba, hace una pausa y vuelve a empezar. El ASR no lo delata:
colapsa el intento dentro de una palabra larguisima o directamente no lo
transcribe: asi que la deteccion se hace sobre el AUDIO (`speech_map.py`).

Como decide:
  1. Parte el segmento por sus silencios internos largos -> sub-tramos de habla.
  2. Re-transcribe cada sub-tramo POR SEPARADO. Es la unica forma de saber que
     dice cada uno: los timestamps globales del ASR estan corridos justo donde
     hay trabas.
  3. Prueba todas las combinaciones de sub-tramos (en orden) contra la linea del
     guion y se queda con la que mejor la dice. La alineacion penaliza el texto
     sobrante, asi que un intento fallido repetido pierde contra la toma limpia.
     Ante empate: menos sub-tramos, y los mas tardios.
  4. Los sub-tramos que sobreviven se emiten como segmentos separados. Al
     concatenar, el silencio de la traba desaparece solo: sin perder palabras.

Uso:  python scripts/refine_takes.py [--silencio 0.40]
Sale: work/plan_corte.json reescrito (+ work/plan_corte_previo.json)
"""
from __future__ import annotations

import argparse
import shutil
from itertools import combinations
from pathlib import Path

from common import WORK, die, fmt_ts, read_json, run, write_json
from select_takes import PERFECT, alinear, tokenizar
from speech_map import mapa_habla, tramos_en
from transcribe import transcribir

PLAN = WORK / "plan_corte.json"
PREVIO = WORK / "plan_corte_previo.json"
AUDIO = WORK / "audio" / "audio_16k_mono.wav"
TMP = WORK / "audio" / "subtramos"

SILENCIO_TRABA = 0.40   # silencio interno que hace sospechar de una traba
PAD_INTERNO = 0.16      # colchon entre sub-tramos que se vuelven a pegar
PRE_ROLL = 0.14
POST_ROLL = 0.28


def transcribir_tramo(a: float, b: float, cache: dict) -> str:
    """Texto de [a,b] del audio original, transcripto de forma aislada."""
    clave = f"{a:.3f}-{b:.3f}"
    if clave in cache:
        return cache[clave]
    TMP.mkdir(parents=True, exist_ok=True)
    trozo = TMP / f"t_{clave.replace('.', '_')}.wav"
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", str(AUDIO),
         "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(trozo)])
    data = transcribir(trozo)
    cache[clave] = (data.get("text") or "").strip()
    return cache[clave]


def mejor_combinacion(subs: list[dict], linea: str) -> list[int]:
    """Indices de los sub-tramos que mejor dicen la linea del guion."""
    g = tokenizar(linea)
    mejor, mejor_score = None, float("-inf")
    for k in range(1, len(subs) + 1):
        for combo in combinations(range(len(subs)), k):
            texto = " ".join(subs[i]["texto"] for i in combo)
            toks = tokenizar(texto)
            if not toks:
                continue
            crudo, _, _, _ = alinear(g, toks)
            score = crudo / (len(g) * PERFECT)
            # Desempate: menos pedazos primero, y a igualdad los mas tardios.
            clave = (round(score, 4), -len(combo), combo[-1])
            actual = (round(mejor_score, 4), -len(mejor), mejor[-1]) if mejor else None
            if actual is None or clave > actual:
                mejor, mejor_score = list(combo), score
    return mejor or list(range(len(subs)))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--silencio", type=float, default=SILENCIO_TRABA)
    args = ap.parse_args()

    if not PLAN.exists():
        die(f"No existe {PLAN}. Corre antes: python scripts/select_takes.py")
    plan = read_json(PLAN)
    tomas = {t["linea"]: t for t in plan["tomas"]}

    print("Mapeando habla real del audio original ...")
    tramos, umbral = mapa_habla(AUDIO)
    print(f"Umbral {umbral:.1f} dB · {len(tramos)} tramos de habla\n")

    cache: dict[str, str] = {}
    nuevos_segmentos, informes = [], []

    for seg in plan["segmentos"]:
        habla = tramos_en(tramos, seg["ini"], seg["fin"])
        # Recortar los tramos al segmento y descartar restos minusculos.
        habla = [(max(a, seg["ini"]), min(b, seg["fin"])) for a, b in habla]
        habla = [(a, b) for a, b in habla if b - a >= 0.05]

        # Agrupar: solo un silencio largo parte el segmento.
        grupos: list[list[tuple[float, float]]] = []
        for t in habla:
            if grupos and (t[0] - grupos[-1][-1][1]) < args.silencio:
                grupos[-1].append(t)
            else:
                grupos.append([t])

        if len(grupos) <= 1:
            # Sin traba interna, pero los bordes igual se ajustan al habla real:
            # los timestamps del ASR se corren y dejan silencio muerto en la
            # juntura. Solo aprieta, nunca estira (no trae audio que el selector
            # habia dejado afuera).
            if grupos:
                a, b = grupos[0][0][0], grupos[0][-1][1]
                ini = max(seg["ini"], round(a - PRE_ROLL, 3))
                fin = min(seg["fin"], round(b + POST_ROLL, 3))
            else:
                ini, fin = seg["ini"], seg["fin"]
            recorte = (ini - seg["ini"]) + (seg["fin"] - fin)
            if recorte >= 0.05:
                print(f"SEGMENTO {seg['n']} (línea {seg['lineas'][0]}): borde ajustado "
                      f"al habla real, −{recorte:.2f}s de silencio muerto")
            nuevos_segmentos.append({"ini": ini, "fin": fin, "lineas": seg["lineas"]})
            continue

        # Hay silencio interno largo: sospecha de traba.
        # La referencia son TODAS las lineas del segmento, no la primera. Un
        # segmento puede juntar varias lineas contiguas (el selector avisa
        # "tomas pegadas"), y entonces sus silencios internos no son trabas:
        # son los puntos entre una frase y la siguiente. Midiendo contra
        # `lineas[0]` los sub-tramos de las demas lineas puntuan pesimo y se
        # descartan: o sea que el refinado borraba frases enteras del guion.
        # Con una sola linea el comportamiento es identico al de antes.
        linea_n = seg["lineas"][0]
        linea = " ".join(tomas[n]["texto_guion"] for n in seg["lineas"])
        etiqueta = (f"línea {linea_n}" if len(seg["lineas"]) == 1
                    else f"líneas {seg['lineas'][0]}-{seg['lineas'][-1]}")
        print(f"SEGMENTO {seg['n']} ({etiqueta}): {len(grupos)} sub-tramos "
              f"separados por silencio ≥ {args.silencio}s: analizando ...")

        subs = []
        for g in grupos:
            a, b = g[0][0], g[-1][1]
            texto = transcribir_tramo(max(0, a - 0.10), b + 0.10, cache)
            subs.append({"ini": a, "fin": b, "texto": texto})
            print(f"   {fmt_ts(a)} → {fmt_ts(b)}  ({b - a:5.2f}s)  «{texto[:70]}»")

        elegidos = mejor_combinacion(subs, linea)
        descartados = [i for i in range(len(subs)) if i not in elegidos]
        print(f"   -> se queda con {[i + 1 for i in elegidos]}, "
              f"descarta {[i + 1 for i in descartados] or 'nada'}")

        if not descartados:
            # No habia traba: los silencios eran las pausas entre una frase y la
            # siguiente. Partir igual no gana nada y cuesta caro: cada pedazo se
            # re-encuadra con PAD_INTERNO (0.08 s), mucho menos que POST_ROLL, y
            # como el borde sale del mapa de energia, la ultima silaba de la
            # frase (que se apaga) queda del lado de afuera. Asi se perdieron
            # palabras enteras en los cortes del 31/08 ("...sistemas de
            # inteligencia ||", "...copiar los ||"). Si no hay nada que sacar,
            # el segmento se deja de una pieza.
            a = subs[elegidos[0]]["ini"]
            b = subs[elegidos[-1]]["fin"]
            nuevos_segmentos.append({
                "ini": round(max(0.0, min(seg["ini"] + 0.0, a - PRE_ROLL)), 3),
                "fin": round(b + POST_ROLL, 3),
                "lineas": seg["lineas"],
            })
            print("   -> no hay nada que descartar: el segmento queda entero")
        else:
            for pos, i in enumerate(elegidos):
                s = subs[i]
                pre = PRE_ROLL if pos == 0 else PAD_INTERNO
                post = POST_ROLL if pos == len(elegidos) - 1 else PAD_INTERNO
                nuevos_segmentos.append({
                    "ini": round(max(0.0, s["ini"] - pre), 3),
                    "fin": round(s["fin"] + post, 3),
                    "lineas": seg["lineas"],
                })

        informes.append({
            "segmento_previo": seg["n"],
            "linea": linea_n,
            "sub_tramos": subs,
            "conservados": [i + 1 for i in elegidos],
            "descartados": [
                {"n": i + 1, "ini": subs[i]["ini"], "fin": subs[i]["fin"],
                 "duracion": round(subs[i]["fin"] - subs[i]["ini"], 3),
                 "texto": subs[i]["texto"]}
                for i in descartados
            ],
            "silencio_interno_cerrado_s": round(
                sum(subs[elegidos[k + 1]]["ini"] - subs[elegidos[k]]["fin"]
                    for k in range(len(elegidos) - 1)), 3),
        })
        print()

    # ── Control: el refinado no puede hacer desaparecer una linea del guion ──
    # Saca trabas, no contenido. Si una linea se queda sin ningun segmento es
    # que la eleccion de sub-tramos se comio una frase entera, y eso no se avisa:
    # frena. (Paso de verdad: midiendo los sub-tramos contra `lineas[0]`, un
    # segmento que juntaba tres frases perdia dos.)
    cubiertas = {n for s in nuevos_segmentos for n in s["lineas"]}
    perdidas = sorted(set(tomas) - cubiertas)
    if perdidas:
        die(f"El refinado dejó sin segmento a la(s) línea(s) {perdidas} del guion. "
            f"Eso no es sacar una traba, es borrar contenido.\n"
            f"       El plan sin refinar quedó intacto en {PLAN}.\n"
            f"       Revisa esos segmentos con: python scripts/inspect_borders.py")

    # Renumerar y recalcular la linea de tiempo nueva.
    offset = 0.0
    for i, s in enumerate(nuevos_segmentos, 1):
        s["n"] = i
        s["duracion"] = round(s["fin"] - s["ini"], 3)
        s["nuevo_ini"] = round(offset, 3)
        offset += s["duracion"]
        s["nuevo_fin"] = round(offset, 3)

    shutil.copy(PLAN, PREVIO)
    antes = plan["resumen"]["duracion_final_s"]
    plan["segmentos"] = nuevos_segmentos
    plan["resumen"]["segmentos"] = len(nuevos_segmentos)
    plan["resumen"]["duracion_final_s"] = round(offset, 3)
    plan["resumen"]["recortado_s"] = round(
        plan["resumen"]["duracion_original_s"] - offset, 3)
    plan["refinado"] = {
        "umbral_silencio_s": args.silencio,
        "umbral_habla_db": round(umbral, 2),
        "segmentos_con_traba": len(informes),
        "detalle": informes,
    }
    write_json(PLAN, plan)

    quitado = sum(d["duracion"] for i in informes for d in i["descartados"])
    huecos = sum(i["silencio_interno_cerrado_s"] for i in informes)
    print("=" * 70)
    print(f"{len(informes)} segmento(s) con traba · {len(plan['segmentos'])} segmentos ahora")
    print(f"Audio trabado descartado: {quitado:.2f}s · "
          f"silencio interno cerrado: {huecos:.2f}s")
    print(f"Duración: {antes:.2f}s → {offset:.2f}s")
    print(f"-> {PLAN}  (el anterior quedó en {PREVIO.name})")


if __name__ == "__main__":
    main()
