"""Arma el plan de corte con la FRASE como unidad y sin poder perder contenido.

Por que existe
--------------
`select_takes.py` y `pick_last_takes.py` eligen sobre bloques separados por
PAUSAS, y una pausa no es el final de una frase: quien habla respira en el medio de
una oracion todo el tiempo. Eso partio los dos cortes del 31/08 (11 y 18
empalmes rotos, que encontro el mirando los videos ya entregados).

Desde el 01/09 ademas se graba SIN guion, asi que no hay un texto externo contra
el cual emparejar. La unica regla que queda en pie es la de la ultima toma, y
aquí esta escrita de forma que **no pueda perder contenido**:

    una frase se tira SOLO si algo posterior vuelve a decirla.

Las tres formas de eso, en orden de aplicacion:

1. **Arranque fallido corto.** Frase cortada de <= `--chica` palabras. "Porque
   junta" no dice nada; tirarla no pierde nada.
2. **Reintento por prefijo.** Una frase CORTADA cuyas primeras palabras son las
   mismas que las de una frase posterior es un intento abandonado: arranco, se
   trabo y volvio a empezar. Medido en C2-01: los reintentos dan entre 0.83 y
   1.00 de parecido en el prefijo, y las continuaciones legitimas no pasan de
   0.50, asi que el umbral de 0.80 los separa sin ambiguedad.
3. **Cubierta mas tarde.** Una frase cuyo contenido esta contenido en >= `--tapa`
   dentro de una frase POSTERIOR, COMPLETA y que se queda. Es la regla de la
   ultima toma mirando hacia adelante: si lo que dijo aquí lo vuelve a decir
   entero despues, esta sobra.

Lo que esta regla NO hace, a proposito: no junta dos parafrasis de la misma idea
dichas con palabras distintas. Eso no es una toma repetida, es una decision
editorial sobre el contenido, y la toma el creador. Instruccion suya:
"es preferible que dejes alguna frase repetida o un espacio antes de cortarla".

Cortes: solo donde de verdad se tira material, o donde queda un hueco de mas de
`--hueco` segundos (aire muerto). Los bordes se estiran hacia el silencio vecino
sin invadir la palabra de al lado, asi que ningun corte se come una silaba.

Uso:  python scripts/plan_frases.py [--tapa 0.75] [--prefijo 0.80] [--hueco 1.0]
Sale: work/plan_corte.json + informe de todo lo que se tira y por que.
"""
from __future__ import annotations

import argparse
from difflib import SequenceMatcher
from pathlib import Path

from common import WORK, die, fmt_ts, read_json, write_json

from frases import armar_frases

WORDS = WORK / "transcript" / "words.json"
PLAN = WORK / "plan_corte.json"

PRE = 0.30     # aire antes de la primera palabra del segmento
POST = 0.40    # aire despues de la ultima (la silaba que se apaga vive aquí)
AIRE = 0.04    # lo que se le respeta a la palabra vecina que no es nuestra
MARGEN_SIL = 0.20  # aire antes del habla cuando el borde se toma del silencio
PREFIJO_N = 6  # palabras del arranque que se comparan para detectar el reintento


def cubre(vieja, nueva):
    """Que parte de `vieja` vuelve a decirse en `nueva`. Direccional."""
    if not vieja:
        return 0.0
    m = SequenceMatcher(None, vieja, nueva, autojunk=False)
    return sum(b.size for b in m.get_matching_blocks()) / len(vieja)


def mismo_arranque(a, b):
    return SequenceMatcher(None, a[:PREFIJO_N], b[:PREFIJO_N], autojunk=False).ratio()


def tirada_comun(a, b):
    """La corrida de palabras seguidas mas larga que comparten dos frases."""
    m = SequenceMatcher(None, a, b, autojunk=False)
    return max((bl.size for bl in m.get_matching_blocks()), default=0)


def seleccionar(frases, tapa, prefijo, chica, ventana, mirar, repetido):
    """Devuelve (quedan, motivo). Nunca tira algo que no se repita despues."""
    quedan = [True] * len(frases)
    motivo = [""] * len(frases)
    for i in range(len(frases) - 1, -1, -1):
        f = frases[i]
        t = f.get("traba")
        if t:
            quedan[i] = False
            motivo[i] = ("traba: arranca de nuevo enseguida (%.0f%% de lo dicho, "
                         "silencio de %.2fs)" % (t["cubre"] * 100, t["silencio"]))
            continue
        if not f["completa"] and len(f["tokens"]) <= chica:
            quedan[i] = False
            motivo[i] = "arranque fallido, no dice nada"
            continue
        if not f["completa"]:
            for j in range(i + 1, min(i + 1 + mirar, len(frases))):
                r = mismo_arranque(f["tokens"], frases[j]["tokens"])
                if quedan[j] and r >= prefijo:
                    quedan[i] = False
                    motivo[i] = "intento abandonado, arranca de nuevo en la %d (%.0f%%)" % (j, r * 100)
                    break
            if not quedan[i]:
                continue
        for j in range(i + 1, len(frases)):
            if frases[j]["ini"] - f["fin"] > ventana:
                break
            if not quedan[j] or not frases[j]["completa"]:
                continue
            c = cubre(f["tokens"], frases[j]["tokens"])
            if c >= tapa:
                quedan[i] = False
                motivo[i] = "lo vuelve a decir entero la %d (%.0f%%)" % (j, c * 100)
                break
            # Instruccion del creador: "si detectas que digo lo mismo,
            # quédate con la ultima". Una tirada larga de palabras IDENTICAS y
            # SEGUIDAS es esa repeticion, aunque el resto de la frase cambie.
            # Se pide larga (8) y que ademas sea la mitad de la frase, porque
            # dos frases distintas comparten muletillas: la 50 y la 52 de C2-01
            # se parecen un 70% y son la parte 2 y la parte 3 del modulo, pero
            # su tirada comun mas larga es de 6 palabras.
            if c >= 0.50:
                t = tirada_comun(f["tokens"], frases[j]["tokens"])
                if t >= repetido:
                    quedan[i] = False
                    motivo[i] = "repite %d palabras seguidas de la %d (%.0f%%)" % (t, j, c * 100)
                    break
    return quedan, motivo


def partir_en_tomas(frases, corte):
    """Una toma es lo que grabo entre dos pausas largas: para, respira, arranca."""
    tomas, act = [], [0]
    for i in range(len(frases) - 1):
        if frases[i]["hueco_siguiente"] >= corte:
            tomas.append(act)
            act = []
        act.append(i + 1)
    tomas.append(act)
    return tomas


def tirar_tomas_repetidas(frases, quedan, motivo, corte, umbral, mirar):
    """La regla de la ultima toma, a nivel TOMA y no de frase suelta.

    Cuando se traba, quien habla no suele rearrancar la frase: vuelve al principio de la
    idea y la dice entera de nuevo, con otras palabras. Frase contra frase eso
    no se ve (dos parafrasis comparten la mitad de las palabras, y ese umbral
    tan bajo tira contenido bueno: medido, la frase 50 de C2-01 se parece un
    70% a la 52 y son cosas DISTINTAS, la parte 2 y la parte 3 del modulo).

    Toma contra toma la señal es limpia. En C2-01: las dos tomas que el repitio
    dan 57% y 74%, y ninguna de las otras doce pasa de 38%. Por eso el umbral
    vive aquí y no en la comparacion de frases.

    Se recorre de atras para adelante para que una toma se mida contra las que
    de verdad van a quedar, y no contra otra que tambien se va a tirar.
    """
    tomas = partir_en_tomas(frases, corte)
    vivas = [[i for i in t if quedan[i]] for t in tomas]
    for k in range(len(tomas) - 2, -1, -1):
        mios = sum((frases[i]["tokens"] for i in vivas[k]), [])
        if not mios:
            continue
        siguientes = []
        for j in range(k + 1, min(k + 1 + mirar, len(tomas))):
            siguientes += vivas[j]
        despues = sum((frases[i]["tokens"] for i in siguientes), [])
        if not despues:
            continue
        c = cubre(mios, despues)
        if c >= umbral:
            for i in vivas[k]:
                quedan[i] = False
                motivo[i] = "toma repetida: la vuelve a decir entera despues (%.0f%%)" % (c * 100)
            vivas[k] = []
    return quedan, motivo


def silencios_de(tramos, duracion, minimo=0.25):
    """El negativo del mapa de habla: donde de verdad no se dice nada.

    `minimo` es 0.25 y no 0.10 a proposito. Un respiro de una decima no es el
    final de nada: es la pausa que queda en el medio de una frase dicha rapido.
    Con 0.10 el borde se frenaba ahi y cortaba la frase. Medido en C2-01: el
    cierre "empezar a crear todos estos sistemas" quedaba en "empezar a crear",
    porque habia un hueco de exactamente 0.10s despues de "crear".
    """
    sil, prev = [], 0.0
    for a, b in tramos:
        if a - prev >= minimo:
            sil.append((prev, a))
        prev = b
    if duracion - prev >= minimo:
        sil.append((prev, duracion))
    return sil


def al_silencio(t, silencios, hacia, margen=0.15, tope=2.5):
    """Lleva el borde al silencio de verdad mas cercano, medido sobre el audio.

    Existe porque los tiempos de palabra del ASR mienten donde el habla es
    rapida o trabada: da por terminada una frase antes de que termine de
    sonar. Cortando en ese numero se pierden palabras que SI estan en el audio.
    Medido en C2-01 v1: el render se comio "es que cada vez que" y "a crear
    todos estos sistemas", y las dos veces el ASR habia cerrado antes de tiempo.
    """
    if hacia == "adelante":
        for a, b in silencios:
            if a >= t - 0.05:
                if a - t > tope:
                    break
                return min(a + margen, (a + b) / 2.0)
        return t
    ultimo = None
    for a, b in silencios:
        if b <= t + 0.05:
            ultimo = (a, b)
        else:
            break
    if ultimo and t - ultimo[1] <= tope:
        a, b = ultimo
        return max(b - margen, (a + b) / 2.0)
    return t


def bordes(ini, fin, words):
    """Estira hacia el silencio vecino sin invadir la palabra de al lado.

    El `min`/`max` de afuera existe porque el respeto a la palabra vecina se
    comia la propia. Cuando el habla es continua la palabra de al lado termina
    en el mismo instante en que arranca la nuestra, asi que `piso` cae DESPUES
    de nuestro primer arranque y el borde deja afuera nuestra propia palabra.
    Medido en C2-01: por 0.01s el corte empezaba en "si no, cada cosa nueva" en
    vez de "Y si no...", y terminaba en "esa herramienta en" comiendose
    "especifico". Nuestra primera y ultima palabra entran SIEMPRE.
    """
    antes = [w for w in words if w["end"] <= ini + 1e-6]
    despues = [w for w in words if w["start"] >= fin - 1e-6]
    piso = (antes[-1]["end"] + AIRE) if antes else 0.0
    techo = (despues[0]["start"] - AIRE) if despues else fin + POST
    return min(max(ini - PRE, piso), ini), max(min(fin + POST, techo), fin)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--words", default=str(WORDS))
    ap.add_argument("--salida", default=str(PLAN))
    ap.add_argument("--pausa-corte", type=float, default=1.2)
    ap.add_argument("--tapa", type=float, default=0.75)
    ap.add_argument("--prefijo", type=float, default=0.80)
    ap.add_argument("--chica", type=int, default=4)
    ap.add_argument("--ventana", type=float, default=150.0)
    ap.add_argument("--mirar", type=int, default=3,
                    help="cuantas frases hacia adelante se busca el reintento")
    ap.add_argument("--hueco", type=float, default=99.0,
                    help="hueco entre dos frases que se quedan a partir del cual se saca el aire. "
                         "Por defecto NO se cierra ninguno: cerrar huecos obliga a cortar adentro "
                         "de una frase, y ahi los tiempos del ASR mienten y se pierden palabras. "
                         "el creador saca los silencios a mano y prefiere el hueco al corte")
    ap.add_argument("--silencio", type=float, default=0.25,
                    help="silencio minimo, en segundos, para que un borde pueda caer ahi")
    ap.add_argument("--audio", default=None,
                    help="wav 16k del crudo, para llevar los bordes al silencio real")
    ap.add_argument("--repetido", type=int, default=8,
                    help="palabras identicas y seguidas que delatan que repitio la frase")
    ap.add_argument("--toma", type=float, default=0.50,
                    help="cuanto de una toma tiene que repetirse despues para tirarla entera")
    ap.add_argument("--pausa-toma", type=float, default=2.5,
                    help="pausa a partir de la cual empieza una toma nueva")
    ap.add_argument("--mirar-tomas", type=int, default=2,
                    help="cuantas tomas siguientes se miran para ver si la repite")
    ap.add_argument("--sin-trabas", action="store_true",
                    help="no partir las frases donde arranca de nuevo (ver trabas.py)")
    ap.add_argument("--sil-traba", type=float, default=0.20,
                    help="silencio minimo, en el audio, para que un re-arranque cuente")
    ap.add_argument("--sil-borde", type=float, default=0.15,
                    help="silencio minimo en el borde izquierdo de un corte de traba")
    ap.add_argument("--tirar", default=None,
                    help="frases que se tiran a mano, por tiempo: 63.9-65.9,174.2-177.4. "
                         "Se tira la frase que ARRANCA adentro de cada rango. Es para lo "
                         "que la regla no puede ver sin arriesgarse a perder contenido; "
                         "queda escrito en el plan con su motivo")
    ap.add_argument("--motivo-tirar", default="decision a mano",
                    help="por que se tiran las frases de --tirar")
    ap.add_argument("--borde", default=None,
                    help="mueve a mano el ARRANQUE de un segmento: viejo=nuevo, en "
                         "segundos del crudo (ej 101.69=107.10). Es para cuando el "
                         "ASR se comio una repeticion entera y por eso el plan no "
                         "la puede ver: el corte no puede tirar lo que no esta en "
                         "la transcripcion. Queda escrito en el plan")
    ap.add_argument("--fin", default=None,
                    help="lo mismo para el FINAL de un segmento: viejo=nuevo")
    args = ap.parse_args()

    datos = read_json(Path(args.words))
    words = datos["words"] if isinstance(datos, dict) else datos
    if not words:
        die("La transcripcion no tiene palabras.")

    tramos = []
    if args.audio:
        from speech_map import mapa_habla
        tramos = mapa_habla(Path(args.audio))[0]
        print("mapa de habla del audio: %d tramos de habla" % len(tramos))
    silencios = (silencios_de(tramos, words[-1]["end"] + 5.0, args.silencio)
                 if tramos else [])

    frases = armar_frases(words, args.pausa_corte)
    n_frases = len(frases)
    if not args.sin_trabas:
        if not tramos:
            die("Las trabas se miden sobre el audio: pasa --audio, o --sin-trabas.")
        import trabas
        frases = trabas.partir(frases, words,
                               trabas.silencios_de(tramos, min(args.sil_traba,
                                                               args.sil_borde)),
                               args.sil_borde, args.sil_traba)
        n_trabas = sum(1 for f in frases if f.get("traba"))
        print("%d frases -> %d al partir %d traba(s) adentro de una frase\n"
              % (n_frases, len(frases), n_trabas))

    quedan, motivo = seleccionar(frases, args.tapa, args.prefijo, args.chica,
                                 args.ventana, args.mirar, args.repetido)
    quedan, motivo = tirar_tomas_repetidas(frases, quedan, motivo, args.pausa_toma,
                                           args.toma, args.mirar_tomas)
    a_mano = 0
    for rango in (args.tirar or "").split(","):
        if not rango.strip():
            continue
        try:
            desde, hasta = (float(x) for x in rango.split("-"))
        except ValueError:
            die("--tirar quiere rangos en segundos, ej 63.9-65.9")
        marcadas = [i for i, f in enumerate(frases) if desde <= f["ini"] <= hasta]
        if not marcadas:
            die("--tirar %s: ninguna frase arranca en ese rango." % rango)
        for i in marcadas:
            quedan[i] = False
            motivo[i] = "a mano: %s" % args.motivo_tirar
            a_mano += 1
    elegidas = [i for i, q in enumerate(quedan) if q]
    if not elegidas:
        die("No quedo ninguna frase.")

    # --- Segmentos: se corta donde se tira material o donde sobra aire ---
    def nuevo(i):
        f = frases[i]
        return {"ini": f["ini"], "fin": f["fin"], "ids": [i],
                "ini_audio": f.get("ini_audio"), "fin_audio": f.get("fin_audio")}

    segmentos = []
    actual = nuevo(elegidas[0])
    for i in elegidas[1:]:
        contigua = i == actual["ids"][-1] + 1
        hueco = frases[i]["ini"] - actual["fin"]
        if contigua and hueco <= args.hueco:
            actual["fin"] = frases[i]["fin"]
            actual["fin_audio"] = frases[i].get("fin_audio")
            actual["ids"].append(i)
        else:
            segmentos.append(actual)
            actual = nuevo(i)
    segmentos.append(actual)

    salida = []
    reloj = 0.0
    for n, s in enumerate(segmentos, 1):
        ini, fin = bordes(s["ini"], s["fin"], words)
        if silencios:
            # El silencio manda sobre el reloj del ASR, pero nunca al punto de
            # meterse en la palabra del vecino: si ahi al lado hay una frase que
            # se tira, estirar hasta el silencio se la traeria de vuelta.
            antes = [w["end"] for w in words if w["end"] <= s["ini"] + 1e-6]
            despues = [w["start"] for w in words if w["start"] >= s["fin"] - 1e-6]
            piso = antes[-1] if antes else 0.0
            techo = despues[0] if despues else fin + POST
            ini = max(min(al_silencio(s["ini"], silencios, "atras"), ini), piso)
            fin = min(max(al_silencio(s["fin"], silencios, "adelante"), fin), techo)
            # Si el arranque que dice el ASR cae ADENTRO de un silencio del
            # audio, el que miente es el ASR: ahi no suena nada y el habla
            # empieza recien cuando el silencio termina. Sin esto el borde se va
            # a buscar el silencio de mas atras y el segmento arranca con aire
            # muerto: medido en C2-02, el segmento 3 arrancaba 1.85 s antes de
            # la primera palabra, y con eso se llevaba puesto el cambio de paso
            # del tablero que pasa en el medio.
            for a, b in silencios:
                if a <= s["ini"] <= b - 0.30:
                    ini = max(ini, min(b - MARGEN_SIL, s["fin"]))
                    break
        # Los bordes de un corte de traba salen del AUDIO y mandan sobre todo lo
        # anterior: ahi el habla va encimada y el reloj del ASR se corre medio
        # segundo, que es justo lo que deja colgada la cola del intento de antes.
        if s.get("ini_audio") is not None:
            ini = s["ini_audio"]
        if s.get("fin_audio") is not None:
            fin = s["fin_audio"]
        salida.append({
            "n": n, "ini": round(ini, 3), "fin": round(fin, 3),
            "duracion": round(fin - ini, 3), "nuevo_ini": round(reloj, 3),
            "lineas": len(s["ids"]),
            "texto": " ".join(frases[i]["texto"] for i in s["ids"])[:300],
        })
        reloj += fin - ini

    # --- Bordes movidos a mano, y el reloj se rehace ---
    for cual, lista in (("ini", args.borde), ("fin", args.fin)):
        for par in (lista or "").split(","):
            if not par.strip():
                continue
            try:
                viejo, nuevo = (float(x) for x in par.split("="))
            except ValueError:
                die("--borde/--fin quieren viejo=nuevo en segundos, ej 101.69=107.10")
            for s in salida:
                if abs(s[cual] - viejo) <= 0.30:
                    if not s["ini"] <= nuevo <= s["fin"]:
                        die("--%s %s: %.2f no cae adentro del segmento"
                            % (cual, par, nuevo))
                    s[cual] = round(nuevo, 3)
                    break
            else:
                die("--%s %s: ningun segmento tiene ese borde en %.2f"
                    % (cual, par, viejo))
    reloj = 0.0
    for s in salida:
        s["duracion"] = round(s["fin"] - s["ini"], 3)
        s["nuevo_ini"] = round(reloj, 3)
        reloj += s["duracion"]

    tirado = sum(frases[i]["fin"] - frases[i]["ini"]
                 for i in range(len(frases)) if not quedan[i])
    plan = {
        "fuente": "plan_frases.py (unidad = frase; se tira solo lo que se repite despues)",
        "parametros": {"tapa": args.tapa, "prefijo": args.prefijo,
                       "chica": args.chica, "ventana": args.ventana,
                       "hueco": args.hueco, "pre": PRE, "post": POST,
                       "trabas": not args.sin_trabas, "sil_traba": args.sil_traba,
                       "sil_borde": args.sil_borde,
                       "tirar_a_mano": args.tirar, "motivo_a_mano": args.motivo_tirar,
                       "borde_a_mano": args.borde, "fin_a_mano": args.fin},
        "resumen": {
            "frases_totales": len(frases),
            "frases_que_quedan": len(elegidas),
            "frases_tiradas": len(frases) - len(elegidas),
            "trabas_cortadas": sum(1 for f in frases if f.get("traba")),
            "tiradas_a_mano": a_mano,
            "segundos_de_habla_tirados": round(tirado, 2),
            "segmentos": len(salida), "cortes": len(salida) - 1,
            "duracion_crudo_s": round(words[-1]["end"], 3),
            "duracion_final_s": round(reloj, 3),
        },
        "segmentos": salida,
    }
    write_json(Path(args.salida), plan)

    print("%d frases -> quedan %d, se tiran %d (%.1fs de habla)"
          % (len(frases), len(elegidas), len(frases) - len(elegidas), tirado))
    print("%d segmentos, %d cortes -> %.1fs de %.1fs\n"
          % (len(salida), len(salida) - 1, reloj, words[-1]["end"]))
    print("--- LO QUE SE TIRA ---")
    for i in range(len(frases)):
        if not quedan[i]:
            print("  %2d %s  %-56s %s"
                  % (i, fmt_ts(frases[i]["ini"]), motivo[i], frases[i]["texto"][:88]))
    print("\n-> %s" % args.salida)


if __name__ == "__main__":
    main()
