"""Parte una frase donde el que habla se traba y vuelve a empezar la misma frase.

Por que existe
--------------
`frases.py` arma la unidad de corte leyendo la puntuacion del ASR, y eso alcanza
para separar una toma de la siguiente. Lo que NO ve es la traba de adentro: el
ASR mete "Ahora, ahora el accionable, ahora el accionable de ahora, el
accionable de ahora, el hace, y el accionable de esta leccion claramente es que,
y ahora, y el accionable de esta leccion es que claramente elijas tu camino."
como UNA sola oracion, porque la puntuo con un solo punto al final. A nivel
frase no hay nada repetido y el corte la deja entera: doce segundos de tropiezo.

Este modulo busca los puntos donde arranca DE NUEVO la misma frase y parte ahi,
para que el resto del pipeline (que ya sabe quedarse con la ultima toma) tire
los intentos anteriores.

Las condiciones que tiene que cumplir un re-arranque, y por que
---------------------------------------------------------------
1. **Silencio real en el audio** (no un hueco del reloj del ASR, que miente
   donde el habla es rapida). El corte cae ahi, asi que si no hay silencio no
   hay donde cortar sin comerse una silaba. Vale para los DOS bordes: el de la
   derecha es el silencio del re-arranque, y el de la izquierda tiene que ser
   otro silencio, el final de un intento anterior ya aceptado, o el arranque de
   la frase. Instruccion del creador: "es preferible que dejes alguna
   frase repetida o un espacio antes de cortarla".

   El reloj del ASR se corre para los DOS lados, asi que nada se decide con el:
   puede poner la palabra medio segundo antes del silencio (C2-02), estirar la
   anterior hasta adentro (video de YouTube) o comprimir una palabra a 20 ms.
   Por eso los silencios se buscan por donde EMPIEZAN y la palabra del
   re-arranque se prueba entre todas las que caen cerca.
2. **Empieza con la misma palabra** y las que siguen dicen lo mismo. Sin la
   condicion de la primera palabra la comparacion se corre un lugar y se lleva
   puesta la de antes: medido, "...mantenimiento de 20 clientes, | puede ser un
   poco un dolor de cabeza" daba 75% con la ventana corrida y tiraba "clientes".
   "Dicen lo mismo" no es "se escriben igual" ("la tarea de nuestros dias" /
   "las tareas de nuestro dia a dia"), y la ventana se achica cuando el intento
   es mas corto que ella ("contra los, | contra los 42%").
3. **Lo que se tira se vuelve a decir, o es corto.** Es la condicion que separa
   una traba de una enumeracion con el mismo encabezado. Medido en C2-02:
   "va a haber usuarios utilizando nuestra aplicacion todos los dias" y
   "va a haber usuarios atravesando pasarelas de pago" arrancan igual pero son
   dos cosas distintas, y lo que se tiraria se recupera despues solo en un 36%.
   Los intentos de verdad dan 75-100%, y los que no llegan son cortos (<= 8
   palabras, <= 3.5 s): un tropiezo no dice nada nuevo.

Dos detalles que cambian el resultado
-------------------------------------
- **Los eslabones encadenados son UN corte.** Si se traba cuatro veces seguidas,
  el corte va del primer intento al arranque bueno. Dos intentos se juntan
  cuando el pedazo que quedo en el medio pasa la misma condicion 3: si no la
  pasa, ahi hay contenido y el corte se parte en dos.
- **La cola de una frase abandonada tambien se mira.** Cuando la frase quedo
  cortada (silencio largo sin puntuacion), la oracion sigue en la frase de al
  lado, asi que un re-arranque puede caer justo en el limite: "...va a haber
  usuarios utilizando nuestra aplicacion todos los dias, va a haber usuarios ||
  va a haber usuarios atravesando pasarelas de pago". La cola se trata como un
  intento mas.
"""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher

VENTANA = 4        # palabras que se comparan para decir "esto lo esta re-empezando"
RATIO = 0.70       # parecido minimo de esa ventana
CUBRE = 0.75       # cuanto de lo que se tira tiene que volver a decirse
CORTO_N = 8        # o, si no se cubre, cuantas palabras puede tener el intento
CORTO_S = 3.5      # y cuantos segundos


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9ñ]", "", t)


def silencios_de(tramos, minimo):
    """Huecos del mapa de habla del audio. Es la unica fuente de bordes fiable."""
    out, ant = [], None
    for a, b in tramos:
        if ant is not None and a - ant >= minimo:
            out.append((ant, a))
        ant = b
    return out


def _igual(a, b):
    """Dos palabras que dicen lo mismo aunque no se escriban igual."""
    return a == b or SequenceMatcher(None, a, b, autojunk=False).ratio() >= 0.80


def _arranca_igual(a, b):
    """Cuanto se parecen dos arranques, dejando pasar la palabra que cambio.

    Dos cosas a la vez, y las dos hacen falta:

    - **Alinea**, no compara por posicion. Un tropiezo repite palabras
      ("Ahora, ahora el accionable" contra "ahora el accionable de"), asi que
      una comparacion posicion contra posicion se desfasa y da 25%.
    - **Una palabra que dice lo mismo cuenta como la misma.** Al volver a
      empezar casi nunca se repite palabra por palabra igual: medido en el
      video de YouTube, "porque en LA TAREA de NUESTROS DIAS" y "porque en LAS
      TAREAS de NUESTRO dia a dia" son el mismo arranque y con igualdad exacta
      daban 50%, asi que el tropiezo quedaba adentro.
    """
    if len(a) < 2 or len(b) < 2:
        return 0.0
    canon = []
    for t in a:
        canon.append(next((u for u in b if _igual(t, u)), t))
    return SequenceMatcher(None, canon, b, autojunk=False).ratio()


def _cubre(vieja, nueva):
    if not vieja:
        return 0.0
    m = SequenceMatcher(None, vieja, nueva, autojunk=False)
    return sum(b.size for b in m.get_matching_blocks()) / len(vieja)


def _sirve(tirado, sigue, dur):
    """Condicion 3: o lo que se tira se vuelve a decir, o es un tropiezo corto."""
    c = _cubre(tirado, sigue)
    return (c >= CUBRE or (len(tirado) <= CORTO_N and dur <= CORTO_S)), c


def _limites(frases, words):
    """Rango de indices de palabra de cada frase, por punto medio."""
    lim, k = [], 0
    for f in frases:
        ini = k
        while k < len(words) and (words[k]["start"] + words[k]["end"]) / 2 <= f["fin"] + 1e-6:
            k += 1
        lim.append((ini, max(k, ini)))
    return lim


TOL = 0.35       # cuanto se le perdona al reloj del ASR al ubicar un silencio
TOL_MAP = 0.45   # y al decir que palabra arranca despues de un silencio


def _silencio_izq(p, words, silencios):
    """El silencio que hay justo antes de la palabra p, medido en el AUDIO.

    La ventana no se pega al hueco que dice el ASR, porque ese reloj miente en
    los dos sentidos y aquí importa por 50 ms. Medido en C2-02: el ASR estira
    "dias," hasta 133.280 cuando el audio se callo en 133.000, y arranca
    "puede" en 283.750 cuando el audio recien vuelve en 284.420. Lo que se pide
    es que el silencio caiga adentro del tramo que ocupan las dos palabras, con
    un margen: un silencio ahi es el limite entre las dos, aunque el reloj este
    corrido.
    """
    if p <= 0:
        return None, None
    # Se mira DONDE EMPIEZA el silencio, no donde termina: cuando el ASR
    # comprime la palabra que sigue (medido en el video de YouTube: pone
    # "porque" en 1251.62-1251.64, 20 ms, cuando el audio recien vuelve en
    # 1252.36) el final del silencio queda fuera de cualquier ventana razonable
    # y el re-arranque se perdia. Que el silencio ARRANQUE entre las dos
    # palabras ya dice que es el limite entre ellas.
    desde, hasta = words[p - 1]["start"] - TOL, words[p]["start"] + TOL
    cand = [(y - x, (x, y)) for x, y in silencios if desde <= x <= hasta]
    if not cand:
        return 0.0, None
    dur, iv = max(cand)
    return dur, iv


def _reinicios(a, b, tok, words, silencios, sil_traba, cola=None):
    """Re-arranques dentro de [a, b): lista de (p, k, dato).

    `cola` es el indice de la primera palabra de la frase siguiente, y solo se
    pasa cuando esta frase quedo abandonada: entonces el limite entre las dos
    tambien es un lugar donde pudo haber vuelto a empezar.

    El silencio del borde izquierdo se mide y se anota, pero NO se filtra aquí:
    un eslabon del medio de una cadena nunca llega a ser un borde de corte, y
    pedirle silencio dejaba sin detectar la cadena entera. El filtro va despues
    de encadenar, sobre el corte que de verdad se va a hacer.
    """
    puntos = []
    for sa, sb in silencios:
        # Un re-arranque pide silencio de sobra; el borde de la izquierda se
        # conforma con menos (`sil_borde`), y por eso la lista viene con todos:
        # con un solo umbral, un silencio de 0.16 s no podia ser borde de nada
        # aunque el filtro del borde pidiera 0.15.
        if sb - sa < sil_traba:
            continue
        if sb < words[a]["start"] or sa > words[b - 1]["end"]:
            continue
        # Cual es la palabra con la que vuelve a arrancar despues del silencio.
        # No hay una sola respuesta posible: el reloj del ASR se corre para los
        # dos lados (en C2-02 pone la palabra 0.6 s ANTES del silencio, en el
        # video de YouTube estira la de antes 0.7 s HACIA ADENTRO), asi que se
        # prueban todas las que caen cerca, en orden, y gana la primera que de
        # verdad sea un re-arranque. Las que no lo son no pasan el resto de las
        # condiciones, asi que probar de mas no afloja nada.
        ks = [i for i in range(a + 1, b)
              if sa - TOL_MAP <= words[i]["start"] <= sb + TOL_MAP and b - i >= 2]
        if ks:
            puntos.append((ks, (sa, sb)))
    if cola is not None and cola < len(words):
        _, iv = _silencio_izq(cola, words, silencios)
        if iv:
            puntos.append(([cola], iv))

    out = []
    for ks, iv_der in puntos:
        sil = round(iv_der[1] - iv_der[0], 3)
        hallado = False
        for k in ks:
            if k - a < 2 or hallado:
                continue
            for p in range(a, k - 1):
                if not _igual(tok[p], tok[k]):
                    continue
                # La ventana se achica cuando el intento es mas corto que ella:
                # si no, se comparan palabras que ya no son parte de lo repetido
                # y un tropiezo de dos palabras nunca llega al umbral. Medido en
                # el video de YouTube: "contra los, | contra los 42% de Fable 5"
                # daba 50% mirando cuatro palabras y 100% mirando dos.
                n = max(2, min(VENTANA, k - p))
                if _arranca_igual(tok[p:p + n], tok[k:k + n]) < RATIO:
                    continue
                tirado = tok[p:k]
                dur = words[k - 1]["end"] - words[p]["start"]
                ok, c = _sirve(tirado, tok[k:k + max(2 * len(tirado), VENTANA)], dur)
                if not ok:
                    continue
                izq, iv_izq = _silencio_izq(p, words, silencios)
                out.append((p, k, {"silencio": sil, "cubre": round(c, 2),
                                   "palabras": len(tirado), "dur": round(dur, 2),
                                   "silencio_izq": None if izq is None else round(izq, 3),
                                   "iv_izq": iv_izq, "iv_der": iv_der}))
                hallado = True
                break
    return out


def _arranque_suelto(a, b, words, silencios, maxpal, sil_min):
    """Dos o tres palabras al principio y despues un silencio largo: arranco mal.

    Es la misma idea de "arranque fallido, no dice nada" que ya aplica el
    selector a una frase entera, pero adentro de una frase que el ASR puntuo de
    un tiron. Medido en C2-02: la clase abre con "Y al final, [1.00 s] y antes
    de meternos de lleno con la inteligencia artificial, primero vamos a
    ubicarnos" -- el ASR le da 1.05 s de hueco, apenas por debajo del 1.2 con el
    que se parten las frases, asi que el tropiezo quedaba pegado al primer
    segundo del video. Se pide poco texto (<= 3 palabras) y un silencio largo
    (>= 0.6 s) porque nadie arranca una frase y para un segundo entero salvo que
    este volviendo a empezar.
    """
    for k in range(a + 1, min(a + maxpal + 1, b - 1)):
        # La coma la puso el ASR y es la que separa el arranque abandonado de la
        # pausa en el medio de una frase. Medido en C2-02: "Y al final, [1.00 s]
        # y antes de meternos..." y "Le podemos pagar, [0.86 s] le podemos
        # cobrar..." son tropiezos y llevan coma; "En [4.00 s] los 3 terminas
        # construyendo..." y "Despues podemos [2.92 s] empezar a trabajar..."
        # son pausas largas en el medio de la oracion, no llevan coma, y tirar
        # el arranque las rompe.
        if not words[k - 1]["text"].strip().endswith((",", ";")):
            continue
        dur, iv = _silencio_izq(k, words, silencios)
        if (dur or 0.0) >= sil_min:
            return (a, k, {"silencio": round(dur, 3), "cubre": 0.0,
                           "palabras": k - a,
                           "dur": round(words[k - 1]["end"] - words[a]["start"], 2),
                           "silencio_izq": None, "iv_izq": None, "iv_der": iv,
                           "arranque": True})
    return None


def _encadenar(rein, tok, words):
    """Tropiezos seguidos son UN corte: del primer intento al arranque bueno.

    Dos intentos se juntan si el pedazo que quedo en el medio pasa la misma
    condicion de "esto se vuelve a decir o es un tropiezo corto". Si no la pasa,
    ahi hay contenido: el corte se queda partido en dos y ese pedazo se salva.
    """
    rein = sorted(rein, key=lambda r: (r[0], r[1]))
    cadenas = []
    for cand in rein:
        p, k, _ = cand
        if not cadenas:
            cadenas.append([cand])
            continue
        _, kk, _ = cadenas[-1][-1]
        if p <= kk:
            cadenas[-1].append(cand)
            continue
        medio = tok[kk:p]
        dur = words[p - 1]["end"] - words[kk]["start"]
        ok, _ = _sirve(medio, tok[k:k + max(2 * len(medio), VENTANA)], dur)
        if ok:
            cadenas[-1].append(cand)
        else:
            cadenas.append([cand])
    return cadenas


def _cerrar(cadena, sil_borde, words):
    """Convierte una cadena de intentos en UN corte, o la recorta hasta poder.

    Si el arranque de la cadena no tiene silencio delante, no hay donde cortar
    ahi: en vez de tirar la cadena entera se le saca el primer eslabon y se
    prueba con el que sigue. Medido en C2-02: "de 20 clientes, puede ser un poco
    un dolor de cabeza, puede ser un poco un dolor, puede ser un poco un dolor
    de cabeza escalar" se dice de un saque hasta "cabeza,", asi que el corte
    largo no existe, pero el corto (el segundo intento) si, y saca una
    repeticion entera.
    """
    for i in range(len(cadena)):
        p, _, d = cadena[i]
        if d["silencio_izq"] is not None and d["silencio_izq"] < sil_borde:
            continue
        k = cadena[-1][1]
        dato = dict(d)
        dato["iv_der"] = cadena[-1][2]["iv_der"]
        dato["silencio"] = cadena[-1][2]["silencio"]
        dato["palabras"] = k - p
        dato["dur"] = round(words[k - 1]["end"] - words[p]["start"], 2)
        dato["eslabones"] = len(cadena) - i
        return (p, k, dato)
    return None


def partir(frases, words, silencios, sil_borde=0.15, sil_traba=0.20,
           maxpal=3, sil_arranque=0.60):
    """Devuelve frases nuevas: los intentos quedan marcados con `traba`.

    Una frase con traba se parte en (intento..., intento..., la buena). Los
    intentos llevan `traba` y `completa=False`: el selector los tira, y quien
    verifique sabe que ese corte cae en un re-arranque y no en el medio de una
    frase.
    """
    tok = [_norm(w["text"]) for w in words]
    lim = _limites(frases, words)
    nuevas = []
    for n, (f, (a, b)) in enumerate(zip(frases, lim)):
        if b - a < 4:
            nuevas.append(f)
            continue
        cola = lim[n + 1][0] if (not f["completa"] and n + 1 < len(lim)) else None
        cadenas = _encadenar(_reinicios(a, b, tok, words, silencios, sil_traba, cola),
                             tok, words)
        cortes = [c for c in (_cerrar(x, sil_borde, words) for x in cadenas) if c]
        suelto = _arranque_suelto(a, b, words, silencios, maxpal, sil_arranque)
        if suelto and not any(p <= suelto[0] < k for p, k, _ in cortes):
            cortes = [suelto] + [c for c in cortes if c[0] >= suelto[1]]
        if not cortes:
            nuevas.append(f)
            continue
        piezas, desde = [], a
        for p, k, d in cortes:
            if p > desde:
                piezas.append((desde, p, None))
            piezas.append((p, min(k, b), d))
            desde = min(k, b)
        if desde < b:
            piezas.append((desde, b, None))
        piezas = [(x, y, d) for x, y, d in piezas if y > x]
        for i, (x, y, d) in enumerate(piezas):
            ultima = i == len(piezas) - 1
            crudo = " ".join(w["text"] for w in words[x:y])
            nuevas.append({
                "ini": words[x]["start"], "fin": words[y - 1]["end"],
                "texto": crudo,
                "tokens": [t for t in (_norm(w["text"]) for w in words[x:y]) if t],
                "completa": f["completa"] if ultima else False,
                "traba": d,
                "motivo_corte": f["motivo_corte"] if ultima else "traba: arranca de nuevo",
                "hueco_siguiente": f["hueco_siguiente"] if ultima else round(
                    words[y]["start"] - words[y - 1]["end"], 3),
            })
    return _bordes_del_audio(nuevas)


def _bordes_del_audio(frases, margen=0.10):
    """Cada corte de traba se lleva su borde medido en el audio, no en el ASR.

    Es la unica parte del plan donde el borde NO puede salir del reloj del ASR:
    una traba es habla rapida y encimada, justo donde ese reloj se corre. En
    C2-02 el ASR arranca la toma buena de "puede ser un poco un dolor de cabeza
    escalar" en 283.750 cuando el audio recien vuelve a sonar en 284.420: sin
    esta pista, el corte deja colgada la cola del intento anterior.
    """
    for i, f in enumerate(frases):
        d = f.get("traba")
        if not d:
            continue
        if d.get("iv_izq") and i > 0:
            x, _ = d["iv_izq"]
            frases[i - 1]["fin_audio"] = round(x + margen, 3)
        if d.get("iv_der") and i + 1 < len(frases):
            _, y = d["iv_der"]
            frases[i + 1]["ini_audio"] = round(y - margen, 3)
    return frases
