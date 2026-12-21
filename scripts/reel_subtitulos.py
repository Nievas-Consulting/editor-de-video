"""Subtitulos de los reels: de las palabras con tiempo a carteles cortos, y su tiempo en ASS.

Sale del reel del lunes 21/09 (receta `recetas/2026-09-21-comercial/armar_lunes.py`), donde
se escribio primero, y lo usan todas las recetas de reel que vinieron despues. Estaba adentro
de ese script y los otros lo importaban desde su carpeta de trabajo, que no viaja con el repo:
por eso vive aquí.

Uso:
    import reel_subtitulos as L
    L.CORRECCIONES = {"CLOUD": "CLAUDE"}   # se corrige el cartel, nunca el audio
    carteles = L.cues(palabras)             # palabras: [{"text", "start", "end"}]
    L.ass_tiempo(3.5)                       # -> "0:00:03.50"
"""
import re
import unicodedata

# palabra mal transcrita -> como tiene que decir el cartel (en mayusculas, sin puntuacion)
CORRECCIONES = {}

ENLACE = {"y", "o", "de", "del", "en", "con", "a", "al", "la", "el", "los", "las", "un", "una",
          "que", "por", "para", "mi", "tu", "su", "sus", "se", "lo", "le", "les", "te", "me",
          "nos", "sin", "es", "no"}


def destrabar(palabras, minimo=3, salto=0.8):
    """Reparte los tiempos de una tanda de palabras que el transcriptor amontono.

    En tres de las cuatro versiones AssemblyAI apila "el peso que venimos hablando y ahi
    es" en 14 centesimas y despues deja un hueco de casi dos segundos. Tal cual, el
    subtitulo pasa en un parpadeo y el siguiente se queda clavado. Se detecta la tanda
    (tres o mas palabras pegadas seguidas de un salto grande) y se reparten los tiempos
    entre el principio de la tanda y la palabra que sigue, a prorrata del largo de cada
    palabra. Para un cartel alcanza: lo que importa es cuando entra, no el centesimo.
    """
    w = [dict(x) for x in palabras]
    i = 0
    while i < len(w) - 1:
        j = i
        while j + 1 < len(w) and w[j + 1]["start"] - w[j]["start"] < 0.06:
            j += 1
        tanda = j - i + 1
        if tanda >= minimo and j + 1 < len(w) and w[j + 1]["start"] - w[i]["start"] > salto:
            a, b = w[i]["start"], w[j + 1]["start"]
            pesos = [len(x["text"]) + 1 for x in w[i:j + 1]]
            total = sum(pesos)
            acum = 0
            for k, peso in enumerate(pesos):
                w[i + k]["start"] = a + (b - a) * acum / total
                acum += peso
                w[i + k]["end"] = a + (b - a) * acum / total
            i = j + 1
        else:
            i += 1
    return w


def normal(s):
    return unicodedata.normalize("NFC", s)


def cues(palabras, max_pal=4, max_car=22, tope_union=26):
    palabras = destrabar(palabras)
    out, act = [], []
    for w in palabras:
        txt = normal(w["text"])
        limpio = re.sub(r"[.,:;!?¡¿]", "", txt).upper()
        limpio = CORRECCIONES.get(limpio, limpio)
        largo = len(" ".join([a["t"] for a in act] + [limpio]))
        if act and (len(act) >= max_pal or largo > max_car):
            out.append(act)
            act = []
        act.append({"t": limpio, "s": float(w["start"]), "e": float(w["end"]),
                    "fin": bool(re.search(r"[.,:;!?]$", txt))})
        if act[-1]["fin"]:
            out.append(act)
            act = []
    if act:
        out.append(act)

    # 1) un subtitulo no termina en palabra de enlace: esa palabra pasa al siguiente
    for i in range(len(out) - 1):
        while len(out[i]) > 1 and out[i][-1]["t"].lower() in ENLACE and not out[i][-1]["fin"]:
            out[i + 1].insert(0, out[i].pop())

    # 2) nada de palabras cortas sueltas: se unen al vecino
    def texto(c):
        return " ".join(p["t"] for p in c)

    cambio = True
    while cambio:
        cambio = False
        for i, c in enumerate(out):
            if len(c) != 1 or len(c[0]["t"]) > 6:
                continue
            ant = out[i - 1] if i > 0 else None
            sig = out[i + 1] if i + 1 < len(out) else None
            if c[0]["fin"] and ant and not ant[-1]["fin"] and len(texto(ant + c)) <= tope_union:
                out[i - 1] = ant + c
                del out[i]
                cambio = True
                break
            if sig and not c[0]["fin"]:
                out[i + 1] = c + sig
                del out[i]
                cambio = True
                break

    # 3) lo que quedo largo se parte donde las dos mitades quedan mas parejas
    res = []
    for c in out:
        while len(texto(c)) > tope_union and len(c) > 1:
            mejor = None
            for k in range(1, len(c)):
                if c[k - 1]["t"].lower() in ENLACE:
                    continue
                d = abs(len(texto(c[:k])) - len(texto(c[k:])))
                if mejor is None or d < mejor[0]:
                    mejor = (d, k)
            if not mejor:
                break
            res.append(c[:mejor[1]])
            c = c[mejor[1]:]
        res.append(c)
    return [c for c in res if c]


def ass_tiempo(s):
    h = int(s // 3600)
    m = int(s % 3600 // 60)
    se = s % 60
    return f"{h}:{m:02d}:{se:05.2f}"

