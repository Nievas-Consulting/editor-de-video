"""Verifica el corte contra el GUION ESCRITO del classroom. Juez independiente.

Por que existe
--------------
`verify_cut.py` compara el video contra `work/guion-final.txt`, y ese guion sale
del propio crudo. Si la unidad con la que se eligieron las tomas estaba mal, el
guion hereda el error y el verificador lo confirma: el 31/08 firmo APROBADO sobre
dos cortes con 11 y 18 frases partidas al aire. Maker y verifier compartian la
premisa equivocada.

El guion escrito del classroom es la unica fuente que NO salio del crudo. Por eso
es el unico juez independiente que hay, y por eso este control existe aparte.

Lo que NO hace
--------------
**No exige que el video diga el guion palabra por palabra.** quien habla improvisa y
muchas veces dice algo mejor que lo escrito; eso no es un error. Lo que busca es
una frase que **arranca y no termina**, que es otra cosa.

Controles
---------
A  **Frase colgada.** Una frase del video que termina en una palabra que no puede
   cerrar una frase en castellano (preposicion, conjuncion, articulo,
   determinante, posesivo, clitico) o en un verbo que se quedo sin su
   complemento ("va a", "te intenta"). No mira el guion: es gramatica.
B  **Cola que en el guion siempre sigue.** Las ultimas palabras de una frase del
   video forman un grupo que en el guion escrito aparece SIEMPRE con algo
   despues y NUNCA cerrando una frase. Ahi falta lo que seguia:
   "...sistemas de inteligencia" cuando en el guion "de inteligencia" siempre
   lleva "artificial".
C  **Arranque que en el guion siempre viene precedido.** Lo mismo del otro lado:
   "parte se apoya de la anterior" cuando en el guion es "Cada parte se apoya".
   Ahi el empalme se comio la primera palabra.
D  **Palabra cortada.** La ultima palabra de una frase del video es un prefijo
   estricto de la palabra que el guion tiene ("cobrar" / "cobrarlos").
E  **Bloque del guion que no aparece.** Cada `##` del guion tiene que dejar
   rastro en el video.
F  **Repeticion no explicada.** Un grupo de 4+ palabras repetido en el video que
   NO este repetido tambien en el guion escrito. El descuento es contra el guion
   y no contra un umbral, porque la leccion 2 repite a proposito la misma
   estructura de cinco tiempos en los tres modelos.

Uso:  python scripts/verify_contra_guion.py --video output/C2/C2-01-limpio.mp4 \
          --guion ".../C2/guiones/01-introduccion-guion.md"
Sale: work/verificacion_guion.json   (exit 0 aprobado / 1 rechazado)
"""
from __future__ import annotations

import argparse
import json as _json
import re
import sys
import unicodedata
from pathlib import Path

from common import WORK, die, run, write_json
from transcribe import transcribir

OUT = WORK / "verificacion_guion.json"
AUDIO = WORK / "audio" / "verificacion_guion_16k.wav"

CIERRA = (".", "?", "!", "…")
CORTADA = ("\u2014", "-", "\u2013")   # raya larga, guion y raya media: como el ASR marca una palabra cortada

# Palabras que no pueden cerrar una frase en castellano.
NO_CIERRA = {
    "a", "ante", "bajo", "con", "contra", "de", "desde", "durante", "en",
    "entre", "hacia", "hasta", "mediante", "para", "por", "segun", "sin",
    "sobre", "tras", "del", "al",
    "y", "e", "o", "u", "ni", "que", "pero", "sino", "aunque", "porque",
    "pues", "mientras", "cuando", "como", "si", "asi",
    "el", "la", "los", "las", "un", "una", "unos", "unas", "lo",
    # Solo determinantes que NUNCA son pronombre. "este", "todo", "mucho",
    # "otro", "tanto" cierran frases perfectas como pronombres ("aprendiste
    # mucho", "los problemas que tienen estos") y meterlos da falsos positivos.
    "cada", "ningun", "algun", "cualquier",
    # "mucha"/"muchas" en femenino son determinante casi siempre ("llegar a
    # mucha gente"); "mucho"/"muchos" si son pronombre y no entran.
    "mucha", "muchas",
    "mi", "mis", "tu", "tus", "su", "sus", "nuestro", "nuestra", "nuestros",
    "nuestras", "vuestro", "vuestra",
    "me", "te", "se", "nos", "os", "le", "les",
    "muy", "tan",
}

# Palabras vacias, para la regla de "frase suelta que quedo de un empalme".
# "ya", "solo" y "mas" NO estan en NO_CIERRA porque como adverbios cierran una
# frase perfecta ("entra solo", "escucharme a mi"), pero solas son un resto.
SUELTA = NO_CIERRA | {"ya", "solo", "solamente", "aun", "mas", "bien", "entonces"}

# Palabras de funcion: si lo que el guion pone despues de un grupo es una de
# estas, que falte no cambia el sentido y no alcanza para decir que la frase
# quedo cortada. Solo se rechaza cuando lo que falta es una palabra con carga.
FUNCION = NO_CIERRA | {"ya", "solo", "solamente", "aun", "mas", "no", "es",
                       "son", "esta", "estan", "ser", "hay", "tambien"}

# Verbos que dejan la frase abierta si no viene su complemento.
VERBO_ABIERTO = {
    "va", "van", "vas", "voy", "vamos", "iba", "iban",
    "puede", "pueden", "puedes", "podes", "puedo", "podemos",  # texto-hablado
    "quiere", "quieren", "quieres", "queres", "quiero", "queremos",  # texto-hablado
    "suele", "suelen", "vuelve", "vuelven", "intenta", "intentan",
    "debe", "deben", "empieza", "empiezan", "deja", "dejan", "acaba", "acaban",
    "sigue", "siguen", "hay",
}

MIN_TOKENS_FRASE = 2
COLA_N = (3, 2)
MIN_COBERTURA_BLOQUE = 0.25
# 5 y no 4: en el habla normal hay anaforas de cuatro palabras a proposito
# ("no vamos a estar construyendo, o vamos a estar construyendo muy poco"), y
# el paralelismo de los tres modelos las multiplica. Una toma que sobrevivio al
# corte repite una clausula entera, no cuatro palabras.
N_REPE = 5
VENTANA_REPE = 40   # palabras: mas lejos que esto ya es repeticion tematica


def sin_tildes(t):
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def toks(t):
    return re.findall(r"[a-z0-9ñ]+", sin_tildes(t))


def toks_con_tilde(t):
    """Igual que toks() pero conservando las tildes.

    Hace falta para el control A: sin tilde, "mi" (pronombre, cierra una frase
    perfecta: "escucharme a mi") se confunde con "mi" (posesivo, no cierra), y
    "mas" adverbio con "mas" conjuncion. Estripar tildes ahi da falsos positivos
    sobre cortes buenos.
    """
    return re.findall(r"[a-z0-9ñáéíóúü]+", t.lower())


def partir_frases_texto(texto):
    partes = re.split(r"(?<=[.!?…])\s+", texto)
    return [p.strip() for p in partes if toks(p)]


def hablado(texto):
    """Bloques `##` con su texto hablado. Mismo separador que C2/verificar.py."""
    bloques = texto.split("\n---\n")
    cuerpo = bloques[1:-1] if len(bloques) > 2 else bloques
    salida, actual = [], None
    for b in cuerpo:
        for linea in b.split("\n"):
            t = linea.strip()
            if not t:
                continue
            if t.startswith("## "):
                actual = {"titulo": t[3:].strip(), "lineas": []}
                salida.append(actual)
                continue
            if t.startswith(("#", "[", "**", "|", "⚠", "*(", "- ", ">")):
                continue
            if actual is None:
                actual = {"titulo": "(sin encabezado)", "lineas": []}
                salida.append(actual)
            actual["lineas"].append(t)
    for b in salida:
        b["texto"] = " ".join(b["lineas"])
        b["frases"] = partir_frases_texto(b["texto"])
    return [b for b in salida if b["texto"].strip()]


def frases_de_words(words, pausa=1.2):
    """Frases del video, armadas con la puntuacion del ASR.

    La unidad de tiempo se deduce: AssemblyAI devuelve milisegundos, pero
    `words.json` del proyecto ya viene en segundos. Un video de mas de 3 horas
    seria necesario para confundir las dos escalas, asi que el corte alcanza.
    """
    if not words:
        return []
    escala = 1000.0 if max(w["end"] for w in words) > 10000 else 1.0
    out, actual = [], []
    quitar = "\"”“')"
    for i, w in enumerate(words):
        actual.append(w)
        limpio = w["text"].strip().rstrip(quitar)
        sig = words[i + 1] if i + 1 < len(words) else None
        hueco = (sig["start"] - w["end"]) / escala if sig else 9e9
        cierra = limpio.endswith(CIERRA)
        if cierra or limpio.endswith(CORTADA) or hueco >= pausa or sig is None:
            crudo = " ".join(x["text"] for x in actual)
            out.append({"cerro_por": ("punto" if cierra else
                                     "guion" if limpio.endswith(CORTADA) else "pausa"),
                        "ini": round(actual[0]["start"] / escala, 2),
                        "fin": round(actual[-1]["end"] / escala, 2),
                        "texto": crudo, "tokens": toks(crudo),
                        "tokens_tilde": toks_con_tilde(crudo),
                        "cierra_con_punto": bool(cierra)})
            actual = []
    return [f for f in out if f["tokens"]]


def ngramas_posicion(frases, n):
    """{ngrama: [veces, veces_al_final, veces_al_inicio]}."""
    d = {}
    for tk in frases:
        for i in range(len(tk) - n + 1):
            g = tuple(tk[i:i + n])
            e = d.setdefault(g, [0, 0, 0])
            e[0] += 1
            if i + n == len(tk):
                e[1] += 1
            if i == 0:
                e[2] += 1
    return d


def repetidos(tokens, n, ventana=None):
    """Grupos de n palabras repetidos. Con `ventana`, solo los que estan cerca.

    Una toma que sobrevivio al corte se repite a si misma a pocas palabras. Una
    repeticion tematica ("de la inteligencia artificial") vuelve minutos despues
    y no es un defecto: sin la ventana, este control rechaza cortes buenos.
    """
    vistos, repes = {}, set()
    for i in range(len(tokens) - n + 1):
        g = " ".join(tokens[i:i + n])
        if g in vistos and (ventana is None or (i - vistos[g]) <= ventana):
            repes.add(g)
        vistos[g] = i
    return repes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--guion", required=True, help="ruta al .md del classroom")
    ap.add_argument("--salida", default=str(OUT))
    ap.add_argument("--words", default=None,
                    help="usa una transcripcion ya hecha (formato AssemblyAI, en "
                         "milisegundos) en vez de volver a transcribir")
    args = ap.parse_args()

    video = Path(args.video)
    guion_path = Path(args.guion)
    if not video.exists():
        die("No existe %s" % video)
    if not guion_path.exists():
        die("No existe %s" % guion_path)

    bloques = hablado(guion_path.read_text(encoding="utf-8"))
    if not bloques:
        die("No pude separar el texto hablado de %s" % guion_path)
    frases_guion = [f for b in bloques for f in b["frases"]]
    tk_guion = [toks(f) for f in frases_guion]
    plano_guion = [t for tk in tk_guion for t in tk]

    if args.words:
        palabras = _json.loads(Path(args.words).read_text(encoding="utf-8"))
        if isinstance(palabras, dict):
            palabras = palabras.get("words", palabras)
        print("Uso la transcripcion ya hecha: %s" % args.words)
    else:
        print("Verificando %s contra %s - transcribiendo de nuevo ..."
              % (video.name, guion_path.name))
        AUDIO.parent.mkdir(parents=True, exist_ok=True)
        run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(video),
             "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(AUDIO)])
        palabras = transcribir(AUDIO).get("words") or []

    frases_video = frases_de_words(palabras)
    plano_video = [t for f in frases_video for t in f["tokens"]]

    # ---------------- A: frase colgada ----------------
    # Solo se juzgan las frases que el ASR cerro de verdad (un punto, o el guion
    # largo con el que marca que alguien se corto). Una frase que se "cierra"
    # solo porque hubo una pausa larga es un corte de tiempo del ASR: terminar
    # ahi en una preposicion significa que hizo una pausa en medio de la frase,
    # que es un hueco (y de eso se ocupa el control de audio de verify_cut.py),
    # no una frase partida por el empalme.
    a, avisos_a = [], []
    for f in frases_video:
        ult = f["tokens_tilde"][-1] if f.get("tokens_tilde") else f["tokens"][-1]
        motivo = None
        if ult in NO_CIERRA:
            motivo = "termina en «%s», que no puede cerrar una frase" % ult
        elif ult in VERBO_ABIERTO:
            motivo = "termina en «%s», un verbo que quedo sin su complemento" % ult
        elif len(f["tokens"]) <= MIN_TOKENS_FRASE and all(
                t in SUELTA or t in VERBO_ABIERTO for t in f["tokens"]):
            motivo = "frase suelta de palabras vacias, resto de un empalme"
        if motivo:
            destino = a if f.get("cerro_por") in ("punto", "guion") else avisos_a
            destino.append({"t": f["ini"], "texto": f["texto"][-90:],
                            "detalle": motivo,
                            "cerro_por": f.get("cerro_por")})

    # ---------------- B y C: contra el guion escrito ----------------
    #
    # La trampa de este control es el falso positivo: el ASR parte las frases
    # donde quiere, y una frase del video que termina donde el guion no termina
    # NO es un defecto si lo que sigue en el video es justamente la continuacion.
    # Por eso las dos direcciones piden lo mismo: que la continuacion NO este.
    b, c, avisos_b = [], [], []
    vistos_b, vistos_c = set(), set()

    def indice_ngramas(n):
        """{ngrama: (veces, veces_al_final, veces_al_inicio, {siguientes}, {previas})}"""
        d = {}
        for tk in tk_guion:
            for i in range(len(tk) - n + 1):
                g = tuple(tk[i:i + n])
                e = d.setdefault(g, [0, 0, 0, set(), set()])
                e[0] += 1
                if i + n == len(tk):
                    e[1] += 1
                else:
                    e[3].add(tk[i + n])
                if i == 0:
                    e[2] += 1
                else:
                    e[4].add(tk[i - 1])
        return d

    idx = {n: indice_ngramas(n) for n in (4, 3)}
    # Indice de una sola palabra, para el caso "de inteligencia -> artificial":
    # una palabra que en el guion SIEMPRE lleva la misma palabra detras y NUNCA
    # cierra una frase.
    idx1 = indice_ngramas(1)

    for k, f in enumerate(frases_video):
        sig = frases_video[k + 1] if k + 1 < len(frases_video) else None
        ant = frases_video[k - 1] if k > 0 else None
        proximas = sig["tokens"][:3] if sig else []
        previa_ult = ant["tokens"][-1] if ant else None

        # --- B: la cola queda cortada ---
        for n in (4, 3):
            if len(f["tokens"]) < n + 1:
                continue
            cola = tuple(f["tokens"][-n:])
            e = idx[n].get(cola)
            if not e or e[1] != 0:
                continue
            if e[3] & set(proximas):
                break  # lo que el guion pone despues SI esta: es corte de frase del ASR
            if all(x in FUNCION for x in e[3]):
                continue  # lo que falta es una palabra vacia: no se pierde sentido
            if e[3] & set(f["tokens"]):
                continue  # el guion la repite a proposito y en el video ya esta
            # Una palabra corta que se pierde en la diccion no es una frase
            # partida. Medido: "para que haga cosas sola" se transcribe siempre
            # sin "sola" (97 ms, muy floja) aun re-transcribiendo ESA ventana
            # sola, con el audio entero adentro del corte. Si ademas la frase
            # cierra bien gramaticalmente, se reporta como aviso y no rechaza.
            corta = all(len(x) <= 5 for x in e[3])
            ult_tk = (f["tokens_tilde"][-1] if f.get("tokens_tilde")
                      else f["tokens"][-1])
            cierra_bien = (ult_tk not in NO_CIERRA and ult_tk not in VERBO_ABIERTO)
            destino = avisos_b if (corta and cierra_bien) else b
            destino.append({"t": f["ini"], "cola": " ".join(cola),
                      "texto": f["texto"][-90:],
                      "sigue_en_el_guion": sorted(e[3])[:3],
                      "detalle": "la frase termina en «%s»; en el guion ese grupo "
                                 "nunca cierra una frase y siempre sigue con %s, "
                                 "y eso no esta en el video"
                                 % (" ".join(cola), sorted(e[3])[:3])})
            vistos_b.add(f["ini"])
            break
        else:
            # --- una sola palabra, pero solo si el guion no la deja cerrar nunca ---
            ult = f["tokens"][-1]
            e = idx1.get((ult,))
            if (e and e[0] >= 2 and e[1] == 0 and len(e[3]) == 1
                    and f["ini"] not in vistos_b
                    and not (e[3] & set(proximas))
                    and not (e[3] & FUNCION)):
                b.append({"t": f["ini"], "cola": ult, "texto": f["texto"][-90:],
                          "sigue_en_el_guion": sorted(e[3]),
                          "detalle": "la frase termina en «%s»; en el guion esa "
                                     "palabra aparece %d veces, nunca cierra una "
                                     "frase y siempre lleva «%s» detras"
                                     % (ult, e[0], sorted(e[3])[0])})
                vistos_b.add(f["ini"])

        # --- C: el arranque quedo sin su palabra de antes ---
        for n in (4, 3):
            if len(f["tokens"]) < n + 1:
                continue
            arr = tuple(f["tokens"][:n])
            e = idx[n].get(arr)
            if not e or e[2] != 0:
                continue
            if previa_ult is not None and previa_ult in e[4]:
                break  # la palabra de antes esta: es corte de frase del ASR
            c.append({"t": f["ini"], "arranque": " ".join(arr),
                      "texto": f["texto"][:90],
                      "antes_en_el_guion": sorted(e[4])[:3],
                      "detalle": "la frase empieza en «%s»; en el guion ese grupo "
                                 "nunca abre una frase y siempre viene despues de "
                                 "%s, y eso no esta en el video"
                                 % (" ".join(arr), sorted(e[4])[:3])})
            vistos_c.add(f["ini"])
            break

    # ---------------- D: palabra cortada ----------------
    d = []
    guion_set = set(plano_guion)
    for f in frases_video:
        ult = f["tokens"][-1]
        if len(ult) < 4 or ult in guion_set:
            continue
        # Una "s" o una vocal de mas es plural o genero, no una palabra cortada:
        # "mucho" / "muchos" no es un corte. Se piden sufijos de verdad.
        variantes = {"s", "es", "n", "a", "o", "as", "os", "e"}
        largas = sorted(g for g in guion_set
                        if g.startswith(ult) and 0 < len(g) - len(ult) <= 4
                        and g[len(ult):] not in variantes)
        if largas:
            d.append({"t": f["ini"], "texto": f["texto"][-90:],
                      "detalle": "la frase termina en «%s», que en el guion es «%s»: "
                                 "la palabra quedo cortada" % (ult, largas[0])})

    # ---------------- E: bloque que no aparece ----------------
    e_falta = []
    texto_video = " ".join(plano_video)
    for i, bl in enumerate(bloques, 1):
        tk = toks(bl["texto"])
        tri = set(" ".join(tk[j:j + 3]) for j in range(len(tk) - 2))
        if not tri:
            continue
        hay = sum(1 for g in tri if g in texto_video) / float(len(tri))
        if hay < MIN_COBERTURA_BLOQUE:
            e_falta.append({"bloque": i, "titulo": bl["titulo"],
                            "cobertura": round(hay, 3)})

    # ---------------- F: repeticion no explicada ----------------
    f_repe = [{"grupo": g} for g in
              sorted(repetidos(plano_video, N_REPE, VENTANA_REPE)
                     - repetidos(plano_guion, N_REPE))]

    motivos = []
    if a:
        motivos.append("%d frase(s) que quedan colgadas (control A)" % len(a))
    if b:
        motivos.append("%d frase(s) cortadas al final contra el guion (control B)" % len(b))
    if c:
        motivos.append("%d frase(s) a las que el empalme les comio el arranque "
                       "(control C)" % len(c))
    if d:
        motivos.append("%d palabra(s) cortadas por el corte (control D)" % len(d))
    if e_falta:
        motivos.append("%d bloque(s) del guion no aparecen: %s (control E)"
                       % (len(e_falta), [x["bloque"] for x in e_falta]))
    if f_repe:
        motivos.append("%d repeticion(es) que no estan en el guion (control F)"
                       % len(f_repe))

    veredicto = {"aprobado": not motivos,
                 "estado": "APROBADO" if not motivos else "RECHAZADO",
                 "motivos": motivos}

    reporte = {
        "veredicto": veredicto,
        "video": str(video), "guion": str(guion_path),
        "metricas": {"bloques_guion": len(bloques),
                     "frases_guion": len(frases_guion),
                     "palabras_guion": len(plano_guion),
                     "frases_video": len(frases_video),
                     "palabras_video": len(plano_video)},
        "a_frases_colgadas": a,
        "a_avisos_pausa_en_medio": avisos_a,
        "b_cola_cortada": b,
        "b_avisos_palabra_corta": avisos_b,
        "c_arranque_comido": c,
        "d_palabra_cortada": d,
        "e_bloques_ausentes": e_falta,
        "f_repeticiones_no_explicadas": f_repe,
        "no_verifica": [
            "que el video diga el guion palabra por palabra: quien habla improvisa "
            "y una frase distinta de la escrita no es un error",
            "el contenido de lo improvisado",
            "nada de la imagen (eso es verify_visual.py)",
        ],
    }
    destino = Path(args.salida)
    write_json(destino, reporte)

    m = reporte["metricas"]
    print("\nGuion: %d bloques, %d frases, %d palabras"
          % (m["bloques_guion"], m["frases_guion"], m["palabras_guion"]))
    print("Video: %d frases, %d palabras\n" % (m["frases_video"], m["palabras_video"]))
    for x in a:
        print("  A  %8.2fs  ...%s   [%s]" % (x["t"], x["texto"], x["detalle"]))
    for x in avisos_a:
        print("  a  (aviso, no rechaza) %8.2fs  ...%s   [%s; el ASR corto por "
              "pausa, no por punto]" % (x["t"], x["texto"], x["detalle"]))
    for x in b:
        print("  B  %8.2fs  ...%s" % (x["t"], x["texto"]))
        print("        %s" % x["detalle"])
    for x in avisos_b:
        print("  b  (aviso, no rechaza) %8.2fs  ...%s" % (x["t"], x["texto"]))
        print("        %s" % x["detalle"])
    for x in c:
        print("  C  %8.2fs  %s..." % (x["t"], x["texto"]))
        print("        %s" % x["detalle"])
    for x in d:
        print("  D  %8.2fs  ...%s" % (x["t"], x["texto"]))
        print("        %s" % x["detalle"])
    for x in e_falta:
        print("  E  bloque %d «%s» cobertura %.0f%%"
              % (x["bloque"], x["titulo"], x["cobertura"] * 100))
    for x in f_repe:
        print("  F  repetido y no esta en el guion: «%s»" % x["grupo"])

    print("\n" + "=" * 70)
    print("VEREDICTO CONTRA EL GUION: %s" % veredicto["estado"])
    for mo in veredicto["motivos"]:
        print("  - %s" % mo)
    print("-> %s" % destino)
    sys.exit(0 if veredicto["aprobado"] else 1)


if __name__ == "__main__":
    main()
