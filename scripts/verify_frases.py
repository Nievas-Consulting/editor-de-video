"""Verifica un corte SIN guion. Dos controles, y los dos tienen que pasar.

Por que existe
--------------
El 31/08 `verify_cut.py` aprobo dos videos con 11 y 18 frases partidas al aire.
El motivo no fue un umbral mal puesto: comparaba el video contra un guion
**derivado de los mismos pedazos** que el corte habia elegido, asi que los
pedazos rotos ERAN el criterio y el video "decia el guion". Un verificador que
mide contra algo que salio del propio proceso confirma el error en vez de
encontrarlo.

Desde el 01/09 se graba sin guion, asi que tampoco hay un texto externo. Lo que
queda como evidencia ajena al proceso son dos cosas distintas, y hacen falta las
dos:

  1. ESTRUCTURA (`--solo-plan`). Para cada juntura del plan se miran las
     palabras del CRUDO que quedan a cada lado y se cuentan las que se salteo.
       - Si no se salteo ninguna, el corte solo saco silencio de adentro de una
        frase: legitimo, no se perdio una palabra.
       - Si se salteo alguna, tiro contenido, y entonces tiene que caer entre
        frase y frase. El criterio es la PUNTUACION QUE DEVOLVIO EL ASR sobre el
        crudo, que no la produjo el selector: no puede confirmarle su propio
        error.
  2. FIDELIDAD. Se re-transcribe el RENDER y se compara con la lista de palabras
     que el plan dice que tendria que haber. Asi se ve si el archivo entregado
     de verdad dice lo que el plan prometio, o si se perdio o se duplico un
     tramo al renderizar.

Por que no se alinea el render directamente contra el crudo: se probo y no
sirve. Con material tan repetido (el mismo concepto dicho tres veces con
palabras parecidas) el alineador engancha los bloques en el lugar equivocado e
inventa junturas rotas donde el plan no corto. Medido en C2-01: 27 "roturas"
sobre un plan de 17 cortes, y la mitad de una sola palabra, o sea ruido de
transcripcion. Comparar el render contra lo que el plan promete es la misma
evidencia fresca sin esa ambiguedad.

Uso:  python scripts/verify_frases.py RENDER.mp4
      python scripts/verify_frases.py --solo-plan              (sin renderizar)
      python scripts/verify_frases.py RENDER.mp4 --words-render cache.json
Sale: exit 0 si pasa todo, exit 1 si falla cualquiera de los dos controles.
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

from common import WORK, die, fmt_ts, read_json, write_json

CIERRA = (".", "?", "!", "…")
CONTEXTO = 10   # palabras a cada lado que se imprimen
FUGA = 3        # corrida de palabras sueltas a partir de la cual se avisa


def norm(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9ñ]", "", t)


def cierra_frase(texto):
    return texto.strip().rstrip("\"”')").endswith(CIERRA)


def arranques(words):
    """Indices de palabra donde EMPIEZA una frase del crudo.

    No sirve mirar si la palabra viene en mayuscula: AssemblyAI arranca en
    minuscula muchas frases que el encadena hablando ("y ahora una parte
    importante..."), y por eso se rechazaban cortes perfectamente sanos. Lo que
    importa es si el segmento arranca donde arranca una frase o si arranca una
    palabra mas adentro, comiendose la primera.
    """
    from frases import armar_frases
    fr = armar_frases(words, 1.2)
    inicios, k = set(), 0
    for f in fr:
        while k < len(words) and words[k]["start"] < f["ini"] - 1e-6:
            k += 1
        inicios.add(k)
    return inicios


def palabras_de(seg, words):
    """Indices de las palabras del crudo que se lleva el segmento.

    Por PUNTO MEDIO, igual que `apply_cut.remapear`. Pedir que la palabra entre
    entera no sirve: cuando dos palabras se encadenan sin aire, el ASR les
    solapa los tiempos, y la primera palabra de la frase siguiente entraba como
    ultima palabra del segmento. Salia una "Y" suelta pegada antes del corte.
    """
    return [k for k, w in enumerate(words)
            if seg["ini"] <= (w["start"] + w["end"]) / 2.0 < seg["fin"]]


def es_rearranque(words, fin_i, ini_d):
    """¿Lo que se salteo era un intento abandonado de lo que viene despues?

    Es el tercer caso legitimo de juntura, ademas de "no saltea nada" y "cae
    entre dos frases del ASR": el que corta una traba de adentro de una frase.

    Se juzga por el RESULTADO, no repitiendo la cuenta del que corto: se miran
    las palabras que quedaron afuera y las que siguen, y se pregunta si en algun
    punto de lo salteado el arranca la misma frase que despues dice entera. Un
    corte que se lleva contenido no cumple eso: lo que se saltea no se parece a
    lo que sigue.

    El segundo caso es el arranque suelto de dos o tres palabras cerrado con
    coma ("Y al final," / "Le podemos pagar,"): ahi no hay que comparar nada,
    porque lo que se fue no llega a decir nada.
    """
    salteadas = [norm(w["text"]) for w in words[fin_i + 1:ini_d]]
    if not salteadas:
        return None
    sigue = [norm(w["text"]) for w in words[ini_d:ini_d + 8]]

    def igual(a, b):
        # Al volver a empezar casi nunca se repite palabra por palabra igual
        # ("la tarea de nuestros dias" / "las tareas de nuestro dia a dia").
        return a == b or SequenceMatcher(None, a, b, autojunk=False).ratio() >= 0.80

    for j in range(len(salteadas)):
        if not igual(salteadas[j], sigue[0]):
            continue
        n = min(4, len(salteadas) - j, len(sigue))
        if n < 2:
            continue
        # Se alinean (un tropiezo repite palabras y una comparacion posicion
        # contra posicion se desfasa) y la palabra que dice lo mismo cuenta
        # como la misma.
        izq = [next((u for u in sigue[:n] if igual(t, u)), t)
               for t in salteadas[j:j + n]]
        if SequenceMatcher(None, izq, sigue[:n], autojunk=False).ratio() >= 0.70:
            return "vuelve a arrancar la misma frase"
    if len(salteadas) <= 3 and words[ini_d - 1]["text"].strip().endswith((",", ";")):
        return "arranque suelto, cerrado con coma"
    # Un tropiezo se repite a si mismo. "Y bueno, el ChatGPT, y bueno, ChatGPT,
    # y bueno, y bueno, y bueno, el ChatGPT," son 15 palabras con 6 pares
    # distintos; cualquier frase con contenido no baja de 1.0.
    pares = [tuple(salteadas[i:i + 2]) for i in range(len(salteadas) - 1)]
    if len(salteadas) >= 6 and len(set(pares)) / float(len(pares)) <= 0.60:
        return "lo salteado se repite a si mismo, es puro tropiezo"
    return None


def silencio_en(t, silencios, margen=0.15):
    """El silencio del audio que cae sobre el instante t (o cerca)."""
    return max((y - x for x, y in silencios
                if x - margen <= t <= y + margen), default=0.0)


def sin_las_del_silencio(fin_i, words, silencios, borde):
    """Devuelve el ultimo indice que de verdad quedo del lado izquierdo.

    El reloj del ASR puede poner una palabra ADENTRO del silencio donde cae el
    corte. Ahi no suena nada, asi que esa palabra NO esta en el segmento de la
    izquierda por mas que el ASR la ubique antes del borde. Medido en C2-01:
    "...empezar a practicar o || o empezar con la parte practica" -- el ASR mete
    esa primera "o" en 160.163-160.196 y el audio esta callado entre 160.140 y
    160.340, o sea que la "o" que se oye es la de despues. Sin esto el control
    ve una "o" colgada al final y rechaza un corte sano.
    """
    for x, y in silencios:
        if x <= borde <= y + 0.05:
            while fin_i > 0 and (words[fin_i]["start"] + words[fin_i]["end"]) / 2 >= x:
                fin_i -= 1
            break
    return fin_i


def con_las_del_silencio(ini_d, words, silencios, borde, inicios):
    """El espejo: la palabra que el ASR mete en el silencio donde ARRANCA el
    segmento sigue siendo del segmento, porque suena despues de ese silencio.

    Medido en el video de YouTube: el audio esta callado entre 244.68 y 252.62,
    el segmento arranca en 252.42 y el ASR pone "Que" en 252.03, adentro del
    silencio. Sin esto el control ve un segmento que arranca en "basicamente",
    una palabra adentro de la frase, y rechaza un corte sano.

    Solo retrocede hasta el arranque de SU PROPIA frase. Sin ese tope se traga
    la cola de la toma descartada de al lado, que con un silencio largo tambien
    cae adentro (paso en C2-02 con "Y es," y con "...tambien vamos a ver,").
    """
    for x, y in silencios:
        if x - 0.05 <= borde <= y:
            # Se mira el ARRANQUE de la palabra, no su punto medio: una palabra
            # que empieza adentro del silencio no puede estar sonando antes.
            # Con el punto medio se colaba la que arranca justo antes del
            # silencio y termina despues ("contra LOS, | contra los 42%").
            while (ini_d > 0 and ini_d not in inicios
                   and words[ini_d - 1]["start"] >= x):
                ini_d -= 1
            break
    return ini_d


def control_estructura(plan, words, inicios, silencios=(), sil_min=0.15):
    """Cada juntura: o no saltea ni una palabra, o cae entre frase y frase."""
    trozos = [palabras_de(s, words) for s in plan["segmentos"]]
    vacios = [i for i, t in enumerate(trozos) if not t]
    if vacios:
        print("  AVISO: los segmentos %s no se llevan ninguna palabra." % vacios)
    rotas, limpias, aire, trabas = [], 0, 0, []
    for i, (a, b) in enumerate(zip(trozos, trozos[1:])):
        if not a or not b:
            continue
        fin_i, ini_d = a[-1], b[0]
        fin_i = sin_las_del_silencio(fin_i, words, silencios,
                                     plan["segmentos"][i]["fin"])
        ini_d = con_las_del_silencio(ini_d, words, silencios,
                                     plan["segmentos"][i + 1]["ini"], inicios)
        salteadas = ini_d - fin_i - 1
        if salteadas <= 0:
            aire += 1
            continue
        izq, der = words[fin_i], words[ini_d]
        ficha = {
            "salteadas": salteadas,
            "cierra": cierra_frase(izq["text"]), "abre": ini_d in inicios,
            "t_izq": izq["end"], "t_der": der["start"],
            "izq": " ".join(w["text"] for w in words[max(0, fin_i - CONTEXTO + 1):fin_i + 1]),
            "der": " ".join(w["text"] for w in words[ini_d:ini_d + CONTEXTO]),
        }
        if ficha["cierra"] and ficha["abre"]:
            limpias += 1
            continue
        motivo = es_rearranque(words, fin_i, ini_d)
        if motivo:
            # Un corte adentro de una frase solo vale si los dos bordes caen en
            # silencio de verdad: ahi el habla va encimada y no hay margen.
            corte = plan["segmentos"][i]
            s_izq = silencio_en(corte["fin"], silencios) if silencios else None
            s_der = (silencio_en(plan["segmentos"][i + 1]["ini"], silencios)
                     if silencios else None)
            ficha.update({"motivo": motivo, "sil_izq": s_izq, "sil_der": s_der})
            # El borde de la derecha SIEMPRE tiene que caer en silencio: ahi
            # arranca la toma buena y no hay margen. El de la izquierda solo se
            # exige cuando la frase no cerro: si el ASR puso un punto, el que
            # habla termino una oracion ahi y ese limite es tan bueno como el de
            # cualquier corte "entre frase y frase", que tampoco pide silencio.
            if silencios and (s_der < sil_min or
                              (s_izq < sil_min and not ficha["cierra"])):
                ficha["motivo"] = ("%s, pero el borde no cae en silencio "
                                   "(%.2fs / %.2fs)" % (motivo, s_izq, s_der))
                rotas.append(ficha)
            else:
                trabas.append(ficha)
            continue
        rotas.append(ficha)
    return trozos, rotas, limpias, aire, trabas


def control_fidelidad(trozos, words, salida, junturas=(), cerca=1.5, grave=4,
                      bordes=(), tol=1.0):
    """El render tiene que decir exactamente lo que el plan promete.

    No toda diferencia es un defecto del corte. Adentro de un segmento el video
    es una copia literal del crudo: ahi no se puede haber perdido una palabra,
    y si la transcripcion difiere es porque el ASR leyo distinto las dos veces
    (tipico donde el se tartamudea: una vez transcribe las tres repeticiones y
    la otra las colapsa en una). Esas se informan, no reprueban.

    Lo que reprueba es una diferencia PEGADA A UNA JUNTURA, que es donde el
    corte si pudo comerse algo, y de `grave` palabras netas para arriba.
    """
    esperado = [words[k] for t in trozos for k in t]
    a = [norm(w["text"]) for w in esperado]
    b = [norm(w["text"]) for w in salida]
    m = SequenceMatcher(None, a, b, autojunk=False)
    iguales = sum(bl.size for bl in m.get_matching_blocks())
    fugas = []
    for tag, i1, i2, j1, j2 in m.get_opcodes():
        if tag == "equal":
            continue
        falta, sobra = i2 - i1, j2 - j1
        if max(falta, sobra) < FUGA:
            continue
        cuando = salida[j1]["start"] if j1 < len(salida) else salida[-1]["end"]
        pegada = any(abs(cuando - j) <= cerca for j in junturas)
        # Una diferencia pegada al BORDE no es una perdida: el corte se hace por
        # tiempo exacto, asi que lo unico que puede faltar es lo que quedo fuera
        # de los bordes, y ahi el reloj del ASR se corre. Medido en el video de
        # YouTube: el ASR del render se comio "eso hagamos, para que" leyendo un
        # "que" de 0.94 s, y el audio del render en ese punto es habla continua.
        # Se pide que TODAS las palabras que faltan esten pegadas a un borde: si
        # el tramo se estira mas alla, ahi si se perdio contenido.
        faltantes = esperado[i1:i2]
        borde = bool(faltantes) and all(
            any(min(abs(w["start"] - b), abs(w["end"] - b)) <= tol for b in bordes)
            for w in faltantes)
        fugas.append({
            "tipo": tag, "faltan": falta, "sobran": sobra,
            "en_juntura": pegada, "en_borde": borde,
            "grave": pegada and (falta - sobra) >= grave and not borde,
            "cuando": cuando,
            "esperado": " ".join(w["text"] for w in esperado[i1:i2])[:160],
            "dice": " ".join(w["text"] for w in salida[j1:j2])[:160],
        })
    return esperado, iguales, fugas


def control_gramatica(salida, words, junturas=(), cerca=1.5):
    """El render leido solo: ¿alguna frase quedo colgada, o una palabra cortada?

    Es el control que faltaba el 31/08, cuando se entregaron dos videos con 11 y
    18 frases partidas al aire: mira el resultado sin saber nada del plan ni de
    donde se corto. Sirve especialmente para los cortes de traba, que son los
    unicos que caen adentro de una frase del ASR.

    Reusa las reglas de `verify_contra_guion.py`, que ya estan probadas contra
    esos dos videos rotos. La unica diferencia es que la palabra cortada se
    busca contra el vocabulario del CRUDO y no contra un guion escrito: sin
    guion, el crudo es la unica lista de palabras completas que hay.
    """
    from verify_contra_guion import (MIN_TOKENS_FRASE, NO_CIERRA, SUELTA,
                                     VERBO_ABIERTO, frases_de_words)

    frases = frases_de_words([{"text": w["text"],
                               "start": int(w["start"] * 1000),
                               "end": int(w["end"] * 1000)} for w in salida])
    vocabulario = {norm(w["text"]) for w in words}
    colgadas, cortadas, propias = [], [], []
    for f in frases:
        ult = f["tokens_tilde"][-1] if f.get("tokens_tilde") else f["tokens"][-1]
        previa = f["tokens"][-2] if len(f["tokens"]) > 1 else ""
        motivo = None
        # "de cada una" cierra perfecto: ahi "una" es pronombre, no articulo.
        # Sale en C2-02 ("analizar las ventajas y desventajas de cada una") y es
        # la frase entera del crudo, no un empalme.
        if previa == "cada" and f["tokens"][-1] in ("un", "una", "uno", "unos", "unas"):
            pass
        elif ult in NO_CIERRA:
            motivo = "termina en «%s», que no puede cerrar una frase" % ult
        elif ult in VERBO_ABIERTO:
            motivo = "termina en «%s», un verbo que quedo sin su complemento" % ult
        elif len(f["tokens"]) <= MIN_TOKENS_FRASE and all(
                t in SUELTA or t in VERBO_ABIERTO for t in f["tokens"]):
            motivo = "frase suelta de palabras vacias, resto de un empalme"
        # Una frase que queda colgada LEJOS de un empalme no la dejo el corte:
        # ahi el video es copia literal del crudo y eso es como se dijo. En el
        # video de YouTube pasa con "...pueda automatizar un proceso, pero cada: 
        # pero claramente cada vez nos estamos acercando", que es un tropiezo
        # del que habla, 16 s lejos del corte mas cercano.
        pegada = any(abs(f["fin"] - j) <= cerca for j in junturas)
        if motivo and f.get("cerro_por") in ("punto", "guion"):
            (colgadas if pegada else propias).append(
                {"t": f["ini"], "texto": f["texto"][-90:], "detalle": motivo})
        plano = f["tokens"][-1]
        if len(plano) >= 4 and plano not in vocabulario:
            variantes = {"s", "es", "n", "a", "o", "as", "os", "e"}
            largas = sorted(g for g in vocabulario
                            if g.startswith(plano) and 0 < len(g) - len(plano) <= 4
                            and g[len(plano):] not in variantes)
            if largas:
                (cortadas if pegada else propias).append(
                    {"t": f["ini"], "texto": f["texto"][-90:],
                     "detalle": "termina en «%s»; en el crudo esa palabra es «%s»"
                                % (plano, largas[0])})
    return colgadas, cortadas, propias


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("render", nargs="?", default=None)
    ap.add_argument("--plan", default=str(WORK / "plan_corte.json"))
    ap.add_argument("--words-crudo", default=str(WORK / "transcript" / "words.json"))
    ap.add_argument("--words-render", default=None)
    ap.add_argument("--guardar", default=None)
    ap.add_argument("--solo-plan", action="store_true")
    ap.add_argument("--audio", default=None,
                    help="wav 16k del CRUDO: sin esto no se puede exigir que un "
                         "corte de traba caiga en silencio de verdad")
    ap.add_argument("--sil-min", type=float, default=0.15,
                    help="silencio minimo, en el audio, en cada borde de una traba")
    ap.add_argument("--visto", default=None,
                    help="junturas que el que edita ya miro a mano, por el segundo "
                         "del crudo que imprime el informe (ej: 134.78,278.90). Se "
                         "siguen listando, con su motivo, pero no cuentan como "
                         "rotas. Es para el corte que la regla no puede explicar y "
                         "una persona si: queda escrito en el doc del dia, no se "
                         "borra del informe")
    args = ap.parse_args()

    plan = read_json(Path(args.plan))
    words = read_json(Path(args.words_crudo))
    words = words["words"] if isinstance(words, dict) else words

    print("Plan  : %d segmentos, %d cortes" % (len(plan["segmentos"]),
                                               len(plan["segmentos"]) - 1))
    print("Crudo : %d palabras, %.1fs\n" % (len(words), words[-1]["end"]))

    silencios = []
    if args.audio:
        from speech_map import mapa_habla
        tramos = mapa_habla(Path(args.audio))[0]
        silencios = [(a, b) for a, b in zip([t[1] for t in tramos],
                                            [t[0] for t in tramos[1:]])
                     if b - a >= 0.10]
        print("Audio : %d tramos de habla, %d silencios de 0.10s o mas\n"
              % (len(tramos), len(silencios)))

    print("=== 1. ESTRUCTURA: donde cae cada corte ===")
    trozos, rotas, limpias, aire, trabas = control_estructura(
        plan, words, arranques(words), silencios, args.sil_min)
    vistas = [float(x) for x in (args.visto or "").replace(" ", "").split(",") if x]
    revisadas = [r for r in rotas
                 if any(abs(r["t_izq"] - v) <= 1.0 for v in vistas)]
    rotas = [r for r in rotas if r not in revisadas]
    print("  %d cortan contenido y caen entre frase y frase" % limpias)
    print("  %d solo sacan silencio (no se saltea ninguna palabra)" % aire)
    print("  %d cortan una traba adentro de una frase" % len(trabas))
    print("  %d revisadas a mano (--visto)" % len(revisadas))
    print("  %d ROTAS\n" % len(rotas))
    for r in revisadas:
        print("  %s REVISADA A MANO (%s; se saltean %d palabras)"
              % (fmt_ts(r["t_izq"]), r.get("motivo") or "la regla no la explica",
                 r["salteadas"]))
        print("     ...%s" % r["izq"])
        print("     %s ...\n" % r["der"])
    for t in trabas:
        print("  %s traba OK (%s; %d palabras; silencio %.2fs / %.2fs)"
              % (fmt_ts(t["t_izq"]), t["motivo"], t["salteadas"],
                 t["sil_izq"] or 0.0, t["sil_der"] or 0.0))
        print("     ...%s" % t["izq"])
        print("     %s ...\n" % t["der"])
    for r in rotas:
        falla = []
        if r.get("motivo"):
            falla.append(r["motivo"])
        if not r["cierra"]:
            falla.append("la frase de la izquierda NO cierra")
        if not r["abre"]:
            falla.append("la de la derecha arranca en el MEDIO de una frase")
        print("  %s (%s; se saltean %d palabras)"
              % (fmt_ts(r["t_izq"]), ", ".join(falla), r["salteadas"]))
        print("     ...%s" % r["izq"])
        print("     %s ...\n" % r["der"])

    if args.solo_plan or not args.render:
        print("RECHAZADO" if rotas else "El plan pasa el control de estructura.")
        sys.exit(1 if rotas else 0)

    render = Path(args.render)
    if not render.exists():
        die("No existe %s" % render)
    if args.words_render:
        salida = read_json(Path(args.words_render))
        salida = salida["words"] if isinstance(salida, dict) else salida
        print("Uso la transcripcion ya hecha de %s\n" % render.name)
    else:
        from transcribe import transcribir
        data = transcribir(render)
        salida = [{"text": w["text"], "start": w["start"] / 1000.0,
                   "end": w["end"] / 1000.0} for w in (data.get("words") or [])]
        if args.guardar:
            # con registro de origen, como verify_cut.py: build_composition.py exige que los
            # tiempos salgan del mismo video que se compone
            import hashlib
            write_json(Path(args.guardar), {
                "origen": {"video": render.name, "sha256_16": hashlib.sha256(render.read_bytes()).hexdigest()[:16],
                           "duracion_s": round(salida[-1]["end"], 3) if salida else 0, "palabras": len(salida)},
                "words": salida})

    print("=== 2. FIDELIDAD: el render dice lo que el plan promete ===")
    junturas = [s["nuevo_ini"] for s in plan["segmentos"][1:]]
    bordes = [x for s in plan["segmentos"] for x in (s["ini"], s["fin"])]
    esperado, iguales, fugas = control_fidelidad(trozos, words, salida, junturas,
                                                 bordes=bordes)
    graves = [f for f in fugas if f["grave"]]
    print("  el plan promete %d palabras, el render dice %d, coinciden %d (%.1f%%)"
          % (len(esperado), len(salida), iguales,
             100.0 * iguales / max(len(esperado), 1)))
    print("  %d tramo(s) de %d palabras o mas que no coinciden, %d GRAVES\n"
          % (len(fugas), FUGA, len(graves)))
    for f in fugas:
        donde = ("EN UNA JUNTURA, pegada al borde: el corte va por tiempo exacto "
                 "y ahi el reloj del ASR se corre" if f["en_juntura"] and f["en_borde"]
                 else "EN UNA JUNTURA" if f["en_juntura"]
                 else "adentro de un segmento: ahi el video es copia literal del "
                      "crudo, asi que es el ASR leyendo distinto, no una perdida")
        print("  %s  faltan %d, sobran %d  (%s)%s"
              % (fmt_ts(f["cuando"]), f["faltan"], f["sobran"], donde,
                 "  <<< GRAVE" if f["grave"] else ""))
        print("     el plan decia : %s" % f["esperado"])
        print("     el render dice: %s\n" % f["dice"])

    print("=== 3. GRAMATICA: el render leido solo ===")
    colgadas, cortadas, propias = control_gramatica(salida, words, junturas)
    print("  %d frase(s) colgada(s) o cortada(s) PEGADAS A UN EMPALME"
          % (len(colgadas) + len(cortadas)))
    print("  %d lejos de todo empalme (es como se dijo en el crudo, no lo hizo "
          "el corte)\n" % len(propias))
    for x in colgadas + cortadas:
        print("  %s  %s  <<< EN UNA JUNTURA" % (fmt_ts(x["t"]), x["detalle"]))
        print("     ...%s\n" % x["texto"])
    for x in propias:
        print("  %s  %s (adentro de un segmento)" % (fmt_ts(x["t"]), x["detalle"]))
        print("     ...%s\n" % x["texto"])

    print()
    if rotas:
        print("RECHAZADO: %d juntura(s) parten una frase por la mitad." % len(rotas))
        sys.exit(1)
    if graves:
        print("RECHAZADO: el render perdio contenido en %d juntura(s)." % len(graves))
        sys.exit(1)
    if colgadas or cortadas:
        print("RECHAZADO: el render deja %d frase(s) colgada(s) y %d palabra(s) "
              "cortada(s)." % (len(colgadas), len(cortadas)))
        sys.exit(1)
    print("APROBADO: ningun corte parte una frase, el render dice exactamente lo "
          "planificado y ninguna frase quedo colgada.")


if __name__ == "__main__":
    main()
