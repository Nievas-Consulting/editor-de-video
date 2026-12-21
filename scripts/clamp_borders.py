"""Un borde de corte nunca puede caer ADENTRO de una palabra vecina.

Por que existe
--------------
`select_takes.py` le suma un colchon fijo a cada toma (PRE_ROLL 0.14 s antes,
POST_ROLL 0.28 s despues). Cuando la toma elegida esta pegada a otra palabra del
crudo: tipico cuando el tramo bueno arranca o termina en el MEDIO de un bloque de
habla continua, que es lo que pasa cuando alguien se repite sin respirar: ese
colchon se mete adentro de la palabra vecina y el corte deja media silaba.

Medido en C2-01: cuatro segmentos con invasion, el peor 0.20 s de la palabra
siguiente (una "Des-" de "Despues" colgada al final del segmento). El ASR no lo
ve (el texto es perfecto) y `refine_takes.py` tampoco puede sacarlo: recorta al
habla real dentro de [ini, fin], y ahi el habla es continua, asi que no hay nada
que apretar.

Que hace
--------
Para cada segmento, mira las palabras del crudo inmediatamente anterior y
posterior a las que el segmento se lleva, y **achica** el colchon hasta que el
borde quede en el hueco entre palabra y palabra. Nunca estira: si no hay
invasion, no toca nada. Nunca corta antes del fin de la ultima palabra propia ni
despues del inicio de la primera (los mismos topes duros de `resolver_solapes`).

Va ENTRE el selector y `refine_takes.py`: despues, el refinado sigue apretando
contra el audio real, y como solo aprieta, lo que este script deja no se pierde.

Segundo trabajo: `--render`
---------------------------
El aire de una juntura se mide bien recien sobre el ARCHIVO RENDERIZADO. El mapa
de habla del crudo y el del render no siempre coinciden: una silaba final que se
apaga (`...copiar los pa-eres`, a -46 dB) es un tramo de 0.20 s en el crudo, y al
re-encodear se parte en dos pedazos de 0.06 s y 0.04 s que caen por debajo del
minimo de habla. El mapa del render la pierde, esos 0.30 s se suman al aire de la
juntura, y `verify_cut.py` ve 0.72 s de silencio interno y rechaza un corte que
suena perfecto. Paso tal cual en C2-01.

Con `--render` el script mide el silencio de cada juntura SOBRE EL RENDER y le
recorta lo justo para bajarlo del limite, con un tope duro: nunca corta antes del
fin del habla segun el mapa del CRUDO (que es el que si oye esa silaba) mas
`MIN_AIRE`. Despues hay que volver a cortar y a verificar.

Uso:  python scripts/clamp_borders.py [--plan work/plan_corte.json]
      python scripts/clamp_borders.py --render output/C2/C2-01-limpio.mp4
Sale: el mismo plan, con los bordes corregidos y `clamp` en el resumen.
"""
from __future__ import annotations

import argparse
from bisect import bisect_left, bisect_right
from pathlib import Path

from common import WORK, die, read_json, run, write_json

PLAN = WORK / "plan_corte.json"
WORDS = WORK / "transcript" / "words.json"

AIRE = 0.03   # cuanto se le deja al hueco entre dos palabras
MINIMO = 0.02  # colchon minimo que se le respeta a la palabra propia

# --- Modo --render ---
MAX_SILENCIO = 0.55   # margen bajo el 0.65 s con el que rechaza verify_cut.py
MIN_AIRE = 0.10       # aire minimo que se le deja al habla despues de recortar
AUDIO_CRUDO = WORK / "audio" / "audio_16k_mono.wav"
AUDIO_RENDER = WORK / "audio" / "render_para_aire_16k.wav"


def _renumerar(plan: dict) -> None:
    offset = 0.0
    for i, s in enumerate(plan["segmentos"], 1):
        s["n"] = i
        s["duracion"] = round(s["fin"] - s["ini"], 3)
        s["nuevo_ini"] = round(offset, 3)
        offset += s["duracion"]
        s["nuevo_fin"] = round(offset, 3)
    plan["resumen"]["segmentos"] = len(plan["segmentos"])
    plan["resumen"]["duracion_final_s"] = round(offset, 3)
    plan["resumen"]["recortado_s"] = round(
        plan["resumen"]["duracion_original_s"] - offset, 3)


AIRE_HUECO = 0.25   # cuanto silencio queda despues de cerrar un hueco


def modo_huecos(plan_path: Path, plan: dict, words: list, umbral: float) -> None:
    """Cierra los silencios largos DENTRO de un segmento, sin tocar palabras.

    `refine_takes.py` ya no parte un segmento cuando no hay nada que descartar,
    porque partirlo con bordes de energia se comia la ultima silaba. Pero un
    respiro largo adentro de un segmento sigue sonando a hueco muerto y
    `verify_cut.py` lo rechaza. Aquí el hueco se cierra midiendo entre el FIN de
    una palabra y el INICIO de la siguiente: por construccion no puede cortar
    ninguna palabra.
    """
    nuevos, cerrados = [], []
    for s in plan["segmentos"]:
        dentro = [w for w in words
                  if w["start"] >= s["ini"] - 0.01 and w["end"] <= s["fin"] + 0.01]
        cortes = []
        for x, y in zip(dentro, dentro[1:]):
            if y["start"] - x["end"] >= umbral:
                cortes.append((x["end"], y["start"]))
        if not cortes:
            nuevos.append(dict(s))
            continue
        ini = s["ini"]
        for fin_p, ini_s in cortes:
            corte_a = round(fin_p + AIRE_HUECO / 2.0, 3)
            corte_b = round(ini_s - AIRE_HUECO / 2.0, 3)
            nuevos.append({"ini": ini, "fin": corte_a, "lineas": s["lineas"]})
            cerrados.append({"segmento": s["n"], "hueco_s": round(ini_s - fin_p, 3),
                             "queda_s": round(AIRE_HUECO, 3),
                             "en_el_crudo_s": round(fin_p, 2)})
            ini = corte_b
        nuevos.append({"ini": ini, "fin": s["fin"], "lineas": s["lineas"]})
    plan["segmentos"] = nuevos
    _renumerar(plan)
    plan["huecos_cerrados"] = {"umbral_s": umbral, "aire_s": AIRE_HUECO,
                               "cantidad": len(cerrados), "detalle": cerrados}
    write_json(plan_path, plan)
    if not cerrados:
        print(f"Ningun hueco interno de mas de {umbral}s. Plan intacto.")
    else:
        print(f"{len(cerrados)} hueco(s) interno(s) cerrados a {AIRE_HUECO}s:")
        for x in cerrados:
            print(f"  seg {x['segmento']:>2}: {x['hueco_s']:.2f}s en el crudo "
                  f"{x['en_el_crudo_s']}s")
    print(f"Duracion del plan: {plan['resumen']['duracion_final_s']:.2f}s")
    print(f"-> {plan_path}")


def modo_proteger(plan_path: Path, plan: dict, words: list) -> None:
    """Ningun segmento se come su propia primera o ultima palabra.

    Va DESPUES de `refine_takes.py`. El refinado pone los bordes con el mapa de
    energia del audio, y una silaba final que se apaga cae por debajo del umbral:
    el borde queda adentro de la palabra y el corte se come el final. Paso en los
    dos cortes del 31/08. Aquí el borde se estira hasta cubrir la palabra propia
    entera, con el tope duro de no invadir a la vecina.
    """
    starts = [w["start"] for w in words]
    ends = [w["end"] for w in words]
    # Indices de palabra que el SELECTOR le asigno a cada linea. Es la unica
    # fuente que sabe donde termina la frase elegida; el solapamiento con el
    # borde no alcanza, porque el ASR deja palabras de 20 ms ("Y") pegadas al
    # final y una palabra que no es del segmento se colaba adentro. Asi salio el
    # "Y || Y si entendes" del corte del 31/08.
    rango = {}
    for tm in plan.get("tomas", []):
        if "ini_idx" in tm and "fin_idx" in tm:
            rango[tm["linea"]] = (tm["ini_idx"], tm["fin_idx"])
    try:
        from speech_map import mapa_habla
        tramos_habla, _ = mapa_habla(AUDIO_CRUDO)
    except Exception:
        tramos_habla = None
    ajustes, dudosas = [], []
    for s in plan["segmentos"]:
        # Propia = la palabra esta adentro de verdad, no apenas rozada por el
        # borde. Con el punto medio solo, una palabra vecina que el colchon toca
        # se contaba como propia y el segmento se la quedaba: asi aparece el
        # "Y || Y si entendes" del empalme siguiente.
        propias = []
        for i, w in enumerate(words):
            dur = max(1e-6, w["end"] - w["start"])
            dentro = min(w["end"], s["fin"]) - max(w["start"], s["ini"])
            if dentro / dur >= 0.6:
                propias.append(i)
        # Si el plan trae los indices del selector, se recorta a las palabras
        # que de verdad son de las lineas de este segmento.
        permitidas = set()
        for n in s["lineas"]:
            if n in rango:
                permitidas.update(range(rango[n][0], rango[n][1] + 1))
        if permitidas:
            filtradas = [i for i in propias if i in permitidas]
            if filtradas:
                propias = filtradas
        if not propias:
            continue
        i0, i1 = propias[0], propias[-1]
        ini_new, fin_new = s["ini"], s["fin"]
        # no comerse la propia
        objetivo_ini = starts[i0] - MINIMO
        objetivo_fin = ends[i1] + MINIMO
        # El ASR a veces amontona varias palabras en 20 ms cada una: son un tramo
        # que no supo ubicar, y el fin de la ultima NO es donde termina el habla
        # (docs/guia/corte.md, "el ASR miente los tiempos"). Ahi el borde se toma del
        # AUDIO. Sin esto se perdio "va recopilando la automatizacion" en C2-02.
        if tramos_habla is not None and (ends[i1] - starts[i1]) <= 0.03:
            fin_real = next((b for a_, b in tramos_habla
                             if a_ <= ends[i1] + 0.05 <= b), None)
            if fin_real and fin_real > ends[i1]:
                objetivo_fin = fin_real + MINIMO
                dudosas.append({"segmento": s["n"], "palabra": words[i1]["text"],
                                "asr_fin": round(ends[i1], 3),
                                "habla_fin": round(fin_real, 3)})
        # no invadir a la vecina
        tope_ini = ends[i0 - 1] + AIRE if i0 > 0 else -1e9
        tope_fin = starts[i1 + 1] - AIRE if i1 + 1 < len(words) else 1e9
        ini_new = max(min(ini_new, objetivo_ini), min(tope_ini, objetivo_ini))
        fin_new = min(max(fin_new, objetivo_fin), max(tope_fin, objetivo_fin))
        d_ini = round(s["ini"] - ini_new, 3)
        d_fin = round(fin_new - s["fin"], 3)
        if abs(d_ini) > 0.005 or abs(d_fin) > 0.005:
            ajustes.append({"segmento": s["n"], "lineas": s["lineas"],
                            "estira_inicio_s": d_ini, "estira_fin_s": d_fin,
                            "primera": words[i0]["text"], "ultima": words[i1]["text"]})
            s["ini"], s["fin"] = round(ini_new, 3), round(fin_new, 3)
    _renumerar(plan)
    plan["clamp_proteger"] = {"segmentos_corregidos": len(ajustes),
                              "detalle": ajustes,
                              "bordes_tomados_del_audio": dudosas}
    write_json(plan_path, plan)
    if not ajustes:
        print("Ningun segmento se comia su primera ni su ultima palabra.")
    else:
        print(f"{len(ajustes)} segmento(s) se comian una palabra propia:")
        for a in ajustes:
            print(f"  seg {a['segmento']:>2} (lineas {a['lineas']}): "
                  f"inicio +{a['estira_inicio_s']:.2f}s «{a['primera']}» / "
                  f"fin +{a['estira_fin_s']:.2f}s «{a['ultima']}»")
    for x in dudosas:
        print(f"  seg {x['segmento']:>2}: el ASR cierra «{x['palabra']}» en "
              f"{x['asr_fin']}s pero el habla sigue hasta {x['habla_fin']}s; "
              f"el borde se toma del audio")
    print(f"Duracion del plan: {plan['resumen']['duracion_final_s']:.2f}s")
    print(f"-> {plan_path}")


def modo_render(plan_path: Path, plan: dict, render: Path) -> None:
    """Recorta el aire de las junturas que el RENDER mide por encima del limite."""
    from speech_map import mapa_habla

    if not render.exists():
        die(f"No existe {render}")
    AUDIO_RENDER.parent.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(render),
         "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(AUDIO_RENDER)])
    tr_render, _ = mapa_habla(AUDIO_RENDER)
    tr_crudo, _ = mapa_habla(AUDIO_CRUDO)

    def fin_habla(desde, hasta, tramos):
        dentro = [b for a, b in tramos if desde <= b <= hasta]
        return max(dentro) if dentro else None

    def ini_habla(desde, hasta, tramos):
        dentro = [a for a, b in tramos if desde <= a <= hasta]
        return min(dentro) if dentro else None

    def silencio_en(punto, tramos):
        """Silencio que rodea a `punto`. None si el punto cae adentro del habla.

        Un tramo de habla puede CRUZAR la juntura: `refine_takes` parte un
        segmento en sub-tramos que se vuelven a pegar con 0.08 s de aire, y el
        habla sigue de largo. Buscar el ultimo fin dentro del segmento anterior
        daba 3.5 s de silencio donde no habia ninguno.
        """
        if any(a <= punto <= b for a, b in tramos):
            return None
        antes = [b for _, b in tramos if b <= punto]
        despues = [a for a, _ in tramos if a >= punto]
        if not antes or not despues:
            return None
        return max(antes), min(despues)

    segs = plan["segmentos"]
    ajustes = []
    for a, b in zip(segs, segs[1:]):
        hueco = silencio_en(a["nuevo_fin"], tr_render)
        if hueco is None:
            continue
        fin_r, ini_r = hueco
        silencio = ini_r - fin_r
        if silencio <= MAX_SILENCIO:
            continue
        falta = silencio - MAX_SILENCIO
        fin_c = fin_habla(a["ini"], a["fin"], tr_crudo)
        ini_c = ini_habla(b["ini"], b["fin"], tr_crudo)
        margen_a = max(0.0, a["fin"] - ((fin_c if fin_c else a["fin"]) + MIN_AIRE))
        margen_b = max(0.0, ((ini_c if ini_c else b["ini"]) - MIN_AIRE) - b["ini"])
        rec_a = round(min(falta, margen_a), 3)
        rec_b = round(min(max(0.0, falta - rec_a), margen_b), 3)
        registro = {"entre": [a["n"], b["n"]],
                    "silencio_render_s": round(silencio, 3),
                    "recorte_fin_s": rec_a, "recorte_inicio_s": rec_b,
                    "queda_s": round(silencio - rec_a - rec_b, 3)}
        if rec_a <= 0.005 and rec_b <= 0.005:
            registro["nota"] = "no hay aire para recortar sin comerse habla"
            ajustes.append(registro)
            continue
        ajustes.append(registro)
        a["fin"] = round(a["fin"] - rec_a, 3)
        b["ini"] = round(b["ini"] + rec_b, 3)

    _renumerar(plan)
    plan["clamp_render"] = {"render": str(render), "max_silencio_s": MAX_SILENCIO,
                            "min_aire_s": MIN_AIRE,
                            "junturas_corregidas": len(ajustes), "detalle": ajustes}
    write_json(plan_path, plan)
    if not ajustes:
        print(f"Ninguna juntura pasa {MAX_SILENCIO}s de silencio en el render. "
              f"Plan intacto.")
    else:
        print(f"{len(ajustes)} juntura(s) con demasiado aire medido en el render:")
        for x in ajustes:
            print(f"  entre seg {x['entre'][0]} y {x['entre'][1]}: "
                  f"{x['silencio_render_s']:.2f}s -> {x['queda_s']:.2f}s "
                  f"(fin -{x['recorte_fin_s']:.2f}s, inicio +{x['recorte_inicio_s']:.2f}s)"
                  + (f"  {x['nota']}" if x.get("nota") else ""))
    print(f"Duracion del plan: {plan['resumen']['duracion_final_s']:.2f}s")
    print(f"-> {plan_path}   (hay que volver a cortar y verificar)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default=str(PLAN))
    ap.add_argument("--words", default=str(WORDS))
    ap.add_argument("--cerrar-huecos", type=float, default=None,
                    metavar="SEG",
                    help="parte el segmento en los silencios internos de mas de "
                         "SEG segundos MEDIDOS ENTRE PALABRAS del ASR, no por "
                         "energia, y los deja en 0.25 s. Nunca toca una palabra.")
    ap.add_argument("--proteger", action="store_true",
                    help="pasada POSTERIOR al refinado: garantiza que ningun "
                         "segmento se coma su propia primera o ultima palabra")
    ap.add_argument("--render", default=None,
                    help="mide el aire de las junturas sobre este archivo ya "
                         "renderizado y recorta lo que sobra")
    args = ap.parse_args()

    plan_path = Path(args.plan)
    if not plan_path.exists():
        die(f"No existe {plan_path}. Corre antes: python scripts/select_takes.py")
    plan = read_json(plan_path)
    if args.cerrar_huecos:
        modo_huecos(plan_path, plan, read_json(Path(args.words)), args.cerrar_huecos)
        return
    if args.proteger:
        modo_proteger(plan_path, plan, read_json(Path(args.words)))
        return
    if args.render:
        modo_render(plan_path, plan, Path(args.render))
        return
    words = read_json(Path(args.words))
    starts = [w["start"] for w in words]
    ends = [w["end"] for w in words]

    # Las palabras propias de un segmento NO se pueden deducir de [ini, fin]:
    # justo cuando el colchon invade a la vecina, esa vecina cae adentro del
    # rango y se contaria como propia, que es el error que este script arregla.
    # Se leen del plan: cada toma trae su primera y su ultima palabra.
    tomas = {t["linea"]: t for t in plan["tomas"]}

    ajustes = []
    for s in plan["segmentos"]:
        propias = [tomas[n] for n in s["lineas"] if n in tomas]
        if not propias:
            continue
        propia_ini = min(t["primera_palabra_start"] for t in propias)
        propia_fin = max(t["ultima_palabra_end"] for t in propias)
        i0 = bisect_left(starts, propia_ini - 0.001)
        i1 = bisect_right(ends, propia_fin + 0.001) - 1
        if i0 > i1:
            continue

        ini_new, fin_new = s["ini"], s["fin"]
        if i0 > 0:
            tope = ends[i0 - 1] + AIRE          # no arrancar dentro de la anterior
            ini_new = max(ini_new, min(propia_ini - MINIMO, tope))
        if i1 + 1 < len(starts):
            tope = starts[i1 + 1] - AIRE        # no terminar dentro de la siguiente
            fin_new = min(fin_new, max(propia_fin + MINIMO, tope))

        d_ini, d_fin = round(ini_new - s["ini"], 3), round(s["fin"] - fin_new, 3)
        if d_ini > 0.005 or d_fin > 0.005:
            ajustes.append({
                "segmento": s["n"], "lineas": s["lineas"],
                "recorte_inicio_s": d_ini, "recorte_fin_s": d_fin,
                "ini": [s["ini"], round(ini_new, 3)],
                "fin": [s["fin"], round(fin_new, 3)],
            })
            s["ini"], s["fin"] = round(ini_new, 3), round(fin_new, 3)

    offset = 0.0
    for s in plan["segmentos"]:
        s["duracion"] = round(s["fin"] - s["ini"], 3)
        s["nuevo_ini"] = round(offset, 3)
        offset += s["duracion"]
        s["nuevo_fin"] = round(offset, 3)
    plan["resumen"]["duracion_final_s"] = round(offset, 3)
    plan["resumen"]["recortado_s"] = round(
        plan["resumen"]["duracion_original_s"] - offset, 3)
    plan["clamp"] = {"aire_s": AIRE, "minimo_s": MINIMO,
                     "segmentos_corregidos": len(ajustes), "detalle": ajustes}
    write_json(plan_path, plan)

    if not ajustes:
        print("Ningún borde caía adentro de una palabra vecina. Plan intacto.")
    else:
        print(f"{len(ajustes)} segmento(s) con el colchón metido en la palabra vecina:")
        for a in ajustes:
            partes = []
            if a["recorte_inicio_s"] > 0.005:
                partes.append(f"inicio +{a['recorte_inicio_s']:.2f}s")
            if a["recorte_fin_s"] > 0.005:
                partes.append(f"fin −{a['recorte_fin_s']:.2f}s")
            print(f"  seg {a['segmento']:>2} (líneas {a['lineas']}): {', '.join(partes)}")
    print(f"Duración del plan: {plan['resumen']['duracion_final_s']:.2f}s")
    print(f"-> {plan_path}")


if __name__ == "__main__":
    main()
