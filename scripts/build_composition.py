"""Genera composicion/index.html: subtitulos, visuales y efectos, sincronizados.

Nada de tiempos escritos a mano. Todo sale de `words_final.json` (la
transcripcion del video YA cortado), asi que ningun elemento puede quedar
desincronizado del audio.

Para cambiar el look: la constante ESTILO de abajo. Nada mas.
Para cambiar QUE visual va en cada bloque: `composicion/visuales.json`.

El formato no se pregunta ni se configura: sale de `work/source_info.json`, que
lo dedujo midiendo el video. Cada formato trae su propia geometria porque el
encuadre es otro.

Controles que FRENAN el build (no avisan: frenan):
  - alternancia: la misma tecnica no puede caer en dos bloques seguidos
  - dos visuales a pantalla completa no pueden convivir
  - cada palabra hablada tiene que tener subtitulo o visual encima
  - dos subtitulos no pueden estar en pantalla al mismo tiempo
  - el lienzo tiene que medir lo mismo que la geometria con la que se maqueto
  - la caja del bot no puede caer sobre el subtitulo ni sobre los graficos
  - el contraste del texto sobre su placa tiene que pasar AA

Uso:  python scripts/build_composition.py [--estilo acido]
Sale: composicion/index.html  +  work/composicion_reporte.json
"""
from __future__ import annotations

import argparse
import json
import math
import re
import unicodedata
from difflib import SequenceMatcher
from html import escape
from pathlib import Path

from common import ROOT, WORK, die, ffprobe, read_json, run, write_json
from select_takes import PERFECT, alinear, tokenizar

PROY = ROOT / "composicion"
SALIDA = PROY / "index.html"
VIDEO = PROY / "reel_cortado.mp4"
REPORTE = WORK / "composicion_reporte.json"

# ══════════════════════════════════════════════════════════════════════
#  ESTILO: cambia esta constante y cambia todo el look
# ══════════════════════════════════════════════════════════════════════
ESTILO = "claude"

ESTILOS = {
    # Sobrio y calido. El acento es el naranja de Claude y se usa SOLO en
    # detalles (el prompt de la terminal, la luz detras del bot). Los bordes de
    # las tarjetas y los paneles van en blanco al 16%: con el acento en el
    # borde, tres tarjetas seguidas ya pintan de color toda la franja y el
    # video se ve "brandeado". El texto no cambia nunca de color: blanco puro.
    "claude": {
        "tinta": "#FFFFFF",
        "acento": "#D97757",                  # naranja Claude
        "apagado": "#A9A29C",                 # gris calido, no azulado
        "fondo": "#0B0A09",
        "placa_sub": "rgba(11,10,9,0.88)",
        "placa_sub_solido": "#0B0A09",
        "placa_sub_alpha": 0.88,
        "velo": "rgba(7,6,5,0.45)",
        "panel": "rgba(26,23,21,0.95)",
        "borde": "rgba(255,255,255,0.22)",    # neutro a proposito
        "peso_sub": 800,
        "peso_titulo": 800,
        "tracking_sub": "-0.01em",
        # Unica marca de color en las tarjetas: una pestaña de 40x4 px arriba.
        # Va como clave del estilo y no suelta en el CSS para no repintar
        # `acido`, `brasa` ni `hielo`, que quedan igual que siempre.
        "chip_marca": "block",
    },
    "acido": {
        "tinta": "#FFFFFF",
        "acento": "#D7FF3E",
        "apagado": "#9AA0A6",
        "fondo": "#0A0A0B",
        "placa_sub": "rgba(10,10,11,0.88)",   # placa detrás de los subtítulos
        "placa_sub_solido": "#0A0A0B",
        "placa_sub_alpha": 0.88,
        "velo": "rgba(6,6,8,0.45)",           # video atenuado bajo los mockups
        "panel": "rgba(16,17,20,0.94)",
        "borde": "rgba(215,255,62,0.55)",
        "peso_sub": 800,
        "peso_titulo": 800,
        "tracking_sub": "-0.01em",
    },
    "brasa": {
        "tinta": "#FFF7ED",
        "acento": "#FF6B2C",
        "apagado": "#A8A29E",
        "fondo": "#100A07",
        "placa_sub": "rgba(16,10,7,0.88)",
        "placa_sub_solido": "#100A07",
        "placa_sub_alpha": 0.88,
        "velo": "rgba(12,7,5,0.45)",
        "panel": "rgba(26,17,12,0.94)",
        "borde": "rgba(255,107,44,0.55)",
        "peso_sub": 800,
        "peso_titulo": 800,
        "tracking_sub": "-0.01em",
    },
    # Grafito. Sin color de marca y sin color a secas: la jerarquia se hace por
    # LUMINANCIA, no por matiz. Nace de un pedido explicito ("que no
    # use los colores de la marca") y de que
    # el video muestra logos de cinco marcas distintas: cualquier acento fuerte
    # entra a competir con ellos y ademas "brandea" el frame de una de las
    # cinco. El unico "acento" es un blanco apenas frio, que sube el contraste
    # en vez de agregar un color.
    "neutro": {
        "tinta": "#FFFFFF",
        "acento": "#E9EBEF",                  # casi blanco: destaca por brillo
        "apagado": "#9CA1AB",                 # gris frio para etiquetas
        "fondo": "#0C0D0F",
        "placa_sub": "rgba(12,13,15,0.88)",
        "placa_sub_solido": "#0C0D0F",
        "placa_sub_alpha": 0.88,
        "velo": "rgba(8,9,11,0.52)",
        "panel": "rgba(18,20,24,0.95)",
        "borde": "rgba(255,255,255,0.14)",
        "peso_sub": 800,
        "peso_titulo": 700,
        "tracking_sub": "-0.01em",
    },
    "hielo": {
        "tinta": "#F8FAFC",
        "acento": "#5FD8FF",
        "apagado": "#94A3B8",
        "fondo": "#05080D",
        "placa_sub": "rgba(5,8,13,0.88)",
        "placa_sub_solido": "#05080D",
        "placa_sub_alpha": 0.88,
        "velo": "rgba(4,7,12,0.45)",
        "panel": "rgba(12,18,28,0.94)",
        "borde": "rgba(95,216,255,0.55)",
        "peso_sub": 800,
        "peso_titulo": 800,
        "tracking_sub": "-0.01em",
    },
}

# ══════════════════════════════════════════════════════════════════════
#  GEOMETRIA POR FORMATO
#  Vertical: medido sobre los frames reales del crudo (docs/encuadre.md).
#    cara y 10-52% · manos y 78-100% · banda libre y 53-77%
#  Horizontal: medido sobre hook.mp4 (docs/encuadre.md).
#    cara y 8-63% · torso y 63-100% -> NO hay banda libre abajo.
#    Por eso el modo escena: para tener lugar para graficos hay que achicar
#    el video, no queda otra.
# ══════════════════════════════════════════════════════════════════════
GEOMETRIAS = {
    "vertical": {
        "w": 1080, "h": 1920,
        "origen": "medido en docs/encuadre.md",
        "no_tapar": [("cara", 0.10, 0.52), ("manos", 0.78, 1.00)],
        # Los subtítulos van lo mas abajo que permite la zona libre medida
        # (53-77%): la caja termina en 76.8% y las manos entran en 78%. Bajar
        # mas se come un gesto, y el control de `no_tapar` frena el build.
        # El texto queda centrado en 70.5% (antes 65.4%) y la caja es mas baja
        # porque la tipografia bajo de 92 a 76 px y ya no necesita 300.
        "sub_top": 1234, "sub_alto": 240,      # 64.3%-76.8%
        "sub_px": 76, "sub_px_chico": 62, "sub_margen": 64,
        # Los mockups van entre el header de Instagram (0-12%) y los ojos
        # (27-32% = 518-614 px). En 9:16 ese es TODO el aire disponible: más
        # abajo empiezan los ojos, más arriba lo tapa la UI de la app.
        # Por eso el panel es compacto y usa dos columnas cuando hay muchas filas.
        "mock_top": 232, "mock_alto": 286,      # 12%-27%, justo encima de los ojos
        "mock_margen": 60,
        "mock_barra": 56, "mock_pad": 18, "mock_gap": 10,
        "mock_cols_desde": 4,                    # con 4+ filas, dos columnas
        "hook_top": 1018, "hook_alto": 460,     # ocupa la banda libre entera
        "placa_num_top": 560, "placa_num_px": 300,
        "placa_nom_top": 940, "placa_nom_alto": 260, "placa_nom_px": 104,
        "placa_marca_top": 1230, "placa_marca_px": 40,
        "titulo_px": 44, "fila_px": 38, "fila_alto": 96,
    },
    "horizontal": {
        "w": 1920, "h": 1080,
        "origen": "medido en docs/encuadre.md sobre hook.mp4",
        # Plano medio centrado: la cabeza arranca en y 10% y el mentón cae en
        # y 62%. El torso llega hasta el borde de abajo, así que la única franja
        # sin sujeto es el pecho: sirve para texto con placa, no para gráficos.
        "no_tapar": [("cara", 0.08, 0.63)],
        # A pantalla completa el subtítulo va abajo, como en cualquier video de
        # YouTube: en la banda alta quedaba flotando en el medio del pecho.
        "sub_top": 850, "sub_alto": 84,          # 78.7%-86.5%
        "sub_px": 58, "sub_px_chico": 48, "sub_margen": 300,
        # ── modo escena: el video se achica y deja libre la franja de abajo ──
        "esc_escala": 0.58,                      # 1920x1080 -> 1114x626
        "esc_top": 40,                           # borde superior del video achicado
        # En escena el subtítulo sube y queda pegado abajo del video achicado:
        # ahí sí acompaña, y deja lugar para los gráficos.
        "esc_sub_top": 700,                      # 64.8%-72.6%
        "graf_top": 815, "graf_alto": 215,       # franja de gráficos
        "graf_margen": 403,                      # alineada al ancho del video achicado
        "graf_gap": 18,
        "chip_px": 34, "chip_sub_px": 22,
        # El bot de Claude va en la calle que deja el video achicado a la
        # derecha (x 1517-1920, y 40-666): es el único hueco grande del frame
        # en modo escena. Pisa unos píxeles el borde del video para leerse
        # apoyado sobre la pantalla y no flotando al costado. Queda arriba de
        # la banda de subtítulos (700-784) y de la franja de gráficos (815+):
        # un control lo verifica contra la geometría, no queda a ojo.
        # Apoyado en el borde de abajo del video (666) para que tenga piso y no
        # flote a media altura, y pisando 92 px la pantalla para que se lea
        # delante de ella.
        "bot_left": 1425, "bot_top": 359, "bot_w": 430, "bot_h": 307,
        # Los mockups clásicos (cutaway sobre el video) taparían la cara entera
        # en este encuadre. En horizontal se usa el modo escena en su lugar.
        "mock_top": 110, "mock_alto": 300,
        "mock_margen": 330,
        "mock_barra": 56, "mock_pad": 18, "mock_gap": 10,
        "mock_cols_desde": 5,
        "hook_top": 640, "hook_alto": 300,
        "placa_num_top": 210, "placa_num_px": 260,
        "placa_nom_top": 530, "placa_nom_alto": 190, "placa_nom_px": 92,
        "placa_marca_top": 760, "placa_marca_px": 34,
        "titulo_px": 40, "fila_px": 34, "fila_alto": 84,
        # ── modo PIP: el video se achica y se PARA en un lugar del frame ──
        # `escena` ya achicaba, pero siempre al mismo lugar (arriba, centrado) y
        # dejando una franja de 215 px abajo: alcanza para una fila de chips, no
        # para un grafico. Estos destinos liberan MEDIO frame.
        #
        # x/y son el corrimiento del CENTRO del video respecto del centro del
        # lienzo, que es lo que mueve un transform de GSAP. Se calculan a partir
        # del rectangulo que se quiere ocupar, no a ojo: `zona_pip()` lo deriva.
        # `libre` es el rectangulo que queda para el grafico (x, y, ancho, alto).
        # El margen es de 72 px contra el borde del lienzo, igual de los dos
        # lados. Sin el, el video quedaba a 8 px del borde derecho: se lee como
        # un error de encuadre, no como una decision.
        "pip": {
            "derecha": {"escala": 0.50, "caja": (888, 270, 960, 540),
                        "libre": (72, 190, 744, 700)},
            "izquierda": {"escala": 0.50, "caja": (72, 270, 960, 540),
                          "libre": (1104, 190, 744, 700)},
            "arriba": {"escala": 0.44, "caja": (538, 46, 844, 475),
                       "libre": (110, 566, 1700, 448)},
        },
        "pip_radio": 22,
        # ── Chapa de "link en la descripcion" ──
        # No mueve el video: es un rotulo chico que convive con la cara a
        # pantalla completa, porque el CTA del grupo privado se dice mirando a
        # camara y ahi el sujeto no se toca. Va en la columna libre de la
        # izquierda (x 0-15% en el encuadre medido) y bien abajo, apuntando a
        # donde esta la descripcion en YouTube. La caja se declara aquí y no en
        # el CSS suelto para que un control la pueda verificar.
        "flecha_left": 72, "flecha_top": 908, "flecha_w": 530, "flecha_h": 100,
    },
}

# El ASR escribe algunas marcas como suenan. Los subtítulos salen de la
# re-transcripción, así que la corrección va aquí o la marca sale mal en pantalla.
CORRECCIONES = {
    "cloud": "Claude", "clod": "Claude", "claud": "Claude",
    "cloude": "Claude", "clow": "Claude",
}

# Subtitulos
MAX_PALABRAS_GRUPO = 3
MIN_PALABRAS_GRUPO = 2
CORTE_GRUPO = 0.42        # un silencio asi de largo cierra el grupo
MIN_SUB = 0.30            # un subtitulo mas corto que esto no se muestra

# Bot de Claude: entra con el bloque y late despacio mientras dura.
BOT_ENTRADA = 0.46        # lo que tarda en aterrizar
BOT_CICLO = 0.90          # medio latido de la flotacion

# Modo escena: el video empieza a achicarse un poco ANTES del primer grafico,
# asi el hueco ya esta hecho cuando entra el primero, y vuelve a pantalla
# completa apenas termina el bloque.
ENTRADA_ESCENA = 0.38
SALIDA_ESCENA = 0.34

# Modo PIP: el video se corre a un lado y el grafico ocupa lo que libera.
# La entrada es mas larga que la de escena porque el recorrido es mayor
# (ademas de achicarse, se DESPLAZA), y con 0.38s el movimiento se ve brusco.
ENTRADA_PIP = 0.46
SALIDA_PIP = 0.40
PASO_PIP = 0.13          # cascada entre un elemento y el siguiente

# Medidor: lo que tarda en aparecer antes de empezar a vaciarse y lo que se
# queda en cero antes de cortar. Sin el segundo margen el cero no se llega a
# ver: la barra toca el fondo justo en el frame en el que el bloque termina.
ENTRADA_MEDIDOR = 0.45
SALIDA_MEDIDOR = 0.40
MIN_VACIADO = 1.20       # menos que esto no se lee como un vaciado
# El remate del medidor entra tarde a proposito (es el golpe cuando la barra
# toca el fondo), pero tiene que quedar el tiempo suficiente para LEERLO. Con la
# entrada pegada al final quedaba 0.7 s en pantalla: no alcanza para una linea
# de siete palabras. Entra lo mas tarde posible que respete este piso.
MIN_PIE_VISIBLE = 1.60

# Medio latido de la flecha que apunta a la descripcion.
FLECHA_CICLO = 0.75

# Cuanto por debajo del pico de la VOZ tiene que picar el efecto mas fuerte.
# Fijo no sirve: un crudo grabado bajo deja los efectos pisando la voz. Se mide
# el corte y se escalan todos los efectos en proporcion.
SFX_BAJO_LA_VOZ_DB = 6.0

# ...y cuanto puede estar POR ENCIMA de la voz en RMS mientras suena.
# Escalar por pico alcanza para un transitorio, pero no para un sonido
# sostenido: el `impacto` es un golpe de bajo de 2.12 s, asi que su RMS es casi
# su pico, mientras que el de la voz esta 20 dB por debajo del suyo. Medido en
# el hook 0819: con el pico igualado, el impacto quedaba **14.6 dB por encima**
# de la voz en su propia ventana y se comia la frase. Los transitorios (pop,
# whoosh, chime) daban entre +2.9 y +4.6, que es lo que hace que se noten sin
# tapar: por eso el techo es 5 y no 0: no toca lo que ya sonaba bien.
# Es la misma distincion que la cama de musica: el transitorio se mide en pico,
# lo continuo en sonoridad.
SFX_SOBRE_LA_VOZ_RMS_DB = 5.0

# Efectos: nombre -> (archivo, duracion real del manifest, volumen)
SFX = {
    "whoosh":  ("assets/sfx/whoosh.mp3", 0.57, 0.32),
    "impacto": ("assets/sfx/impact-bass-1.mp3", 2.12, 0.38),
    "tecleo":  ("assets/sfx/typing.mp3", 1.50, 0.24),
    "pop":     ("assets/sfx/pop.mp3", 0.72, 0.26),
    "chime":   ("assets/sfx/chime.mp3", 2.50, 0.34),
}

# ── Cama de musica ──
# Cuanto por debajo de la VOZ tiene que sonar la cama. Se mide en LUFS y no en
# pico, porque son cosas distintas: un efecto es un transitorio y lo que molesta
# es su pico; una cama es senal continua y lo que se percibe es su sonoridad.
# Y el LUFS integrado trae gating, asi que el nivel de la voz sale de lo que se
# HABLA y no de los silencios del corte (la media global del reel1 da -33.6 dB
# justamente por las pausas: usarla como referencia dejaria la cama inaudible).
# 18 LU es la separacion de una cama que se percibe sin competir con la voz.
MUSICA_BAJO_LA_VOZ_LU = 15.0
MUSICA_FADE_IN = 0.6
MUSICA_FADE_OUT = 1.5

# La pista de la cama. El audio del a-roll va en la 59 y los efectos de la 60
# para arriba; la cama ocupa el video entero, asi que necesita una propia.
MUSICA_TRACK = 58


# ─────────────────────────── contraste (WCAG) ───────────────────────────

def _canal(v: float) -> float:
    v /= 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def luminancia(hexcolor: str) -> float:
    h = hexcolor.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _canal(r) + 0.7152 * _canal(g) + 0.0722 * _canal(b)


def contraste(a: str, b: str) -> float:
    la, lb = luminancia(a), luminancia(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def rgba(hexcolor: str, alpha: float) -> str:
    """`#RRGGBB` + opacidad -> `rgba(r,g,b,a)`, para derivar velos del acento."""
    h = hexcolor.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def componer(hexcolor: str, alpha: float, fondo: str) -> str:
    """Color resultante de poner `hexcolor` con `alpha` sobre `fondo`."""
    f, g = hexcolor.lstrip("#"), fondo.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(f[i:i + 2], 16) * alpha + int(g[i:i + 2], 16) * (1 - alpha)
        out.append(f"{int(round(c)):02X}")
    return "#" + "".join(out)


def revisar_contraste(est: dict) -> list[dict]:
    """El peor caso es la placa semitransparente sobre el fondo mas claro posible.

    Por eso se compone contra blanco puro: si el video detras es claro, la
    placa se aclara y el texto pierde contraste. Se mide ahi, no sobre negro.
    """
    peor_fondo = componer(est["placa_sub_solido"], est["placa_sub_alpha"], "#FFFFFF")
    mejor_fondo = componer(est["placa_sub_solido"], est["placa_sub_alpha"], "#000000")
    filas = []
    # El acento ya no pinta ninguna palabra del subtítulo (el texto va blanco
    # y no cambia), pero se sigue midiendo contra la placa a propósito: es la
    # superficie más clara del diseño, así que es el peor caso para cualquier
    # texto en color de acento que aparezca en otra parte.
    for nombre, color in (("texto del subtítulo", est["tinta"]),
                          ("texto en color de acento", est["acento"]),
                          # Las etiquetas chicas (el rótulo del medidor, el
                          # título de una zona) van en el gris apagado y nunca
                          # se habían medido. Es el color más flojo del estilo:
                          # si alguno no pasa, es este.
                          ("etiqueta en gris apagado", est["apagado"])):
        for etiqueta, fondo in (("placa sobre video claro", peor_fondo),
                                ("placa sobre video oscuro", mejor_fondo)):
            r = contraste(color, fondo)
            filas.append({
                "elemento": nombre, "sobre": etiqueta,
                "color": color, "fondo": fondo,
                "ratio": round(r, 2),
                # AA texto grande = 3:1; se exige 4.5:1 igual, porque la
                # compresion de video se come los contrastes justos.
                "pasa_AA_grande": r >= 3.0,
                "pasa_AA_normal": r >= 4.5,
            })
    return filas


# ─────────────────────────── datos ───────────────────────────

def normalizar(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def ventanas_de_lineas(palabras: list[dict], lineas: list[str]) -> list[dict]:
    """Ubica cada linea del guion dentro de la transcripcion del video final."""
    plano, idx = [], []
    for i, w in enumerate(palabras):
        for t in tokenizar(w["text"]):
            plano.append(t)
            idx.append(i)

    out, cursor = [], 0
    for n, linea in enumerate(lineas, 1):
        g = tokenizar(linea)
        crudo, a, b, aciertos = alinear(g, plano[cursor:])
        ia, ib = cursor + a, cursor + b
        score = crudo / (len(g) * PERFECT)
        # Mismo umbral que el selector: si allá 0.70 no alcanzaba para elegir la
        # toma, aquí tampoco alcanza para ubicarla.
        if score < 0.70 or ib <= ia:
            die(f"La línea {n} del guion no se encuentra en el video cortado "
                f"(score {score:.2f}). ¿Cambió el corte sin regenerar el guion?")
        wi, wf = idx[ia], idx[ib - 1]
        out.append({
            "linea": n, "texto": linea, "score": round(score, 4),
            "palabra_ini": wi, "palabra_fin": wf,
            "start": palabras[wi]["start"], "end": palabras[wf]["end"],
        })
        cursor = ib
    return out


def agrupar_subtitulos(palabras: list[dict], desde: int, hasta: int) -> list[dict]:
    """Agrupa palabras de a 2-3, cortando en las pausas."""
    grupos, actual = [], []
    for i in range(desde, hasta + 1):
        w = palabras[i]
        if actual:
            hueco = w["start"] - palabras[actual[-1]]["end"]
            if len(actual) >= MAX_PALABRAS_GRUPO or hueco >= CORTE_GRUPO:
                grupos.append(actual)
                actual = []
        actual.append(i)
    if actual:
        grupos.append(actual)

    # Un huerfano de una sola palabra se pega al grupo anterior si entra.
    fusionados = []
    for g in grupos:
        if (fusionados and len(g) < MIN_PALABRAS_GRUPO
                and len(fusionados[-1]) + len(g) <= MAX_PALABRAS_GRUPO
                and palabras[g[0]]["start"] - palabras[fusionados[-1][-1]]["end"] < CORTE_GRUPO):
            fusionados[-1].extend(g)
        else:
            fusionados.append(g)

    return [{"indices": g, "start": palabras[g[0]]["start"],
             "end": palabras[g[-1]]["end"]} for g in fusionados]


def restar(intervalo: tuple[float, float],
           tapones: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Le saca a `intervalo` los tramos tapados. Devuelve lo que queda."""
    partes = [intervalo]
    for ta, tb in sorted(tapones):
        nuevas = []
        for a, b in partes:
            if tb <= a or ta >= b:
                nuevas.append((a, b))
                continue
            if a < ta:
                nuevas.append((a, ta))
            if tb < b:
                nuevas.append((tb, b))
        partes = nuevas
    return [(a, b) for a, b in partes if b - a > 0]


class Pistas:
    """Asigna cada clip a una pista libre.

    En HyperFrames la pista es solapamiento TEMPORAL, no capa visual (el
    apilado lo decide el z-index). Dos clips en la misma pista no pueden
    pisarse, asi que dos efectos seguidos van a pistas distintas solos.
    """

    def __init__(self, desde: int):
        self.desde = desde
        self.ocupado: dict[int, list[tuple[float, float]]] = {}

    def asignar(self, ini: float, fin: float) -> int:
        t = self.desde
        while True:
            libre = all(fin <= a or ini >= b for a, b in self.ocupado.get(t, []))
            if libre:
                self.ocupado.setdefault(t, []).append((ini, fin))
                return t
            t += 1

    def usadas(self) -> int:
        return len(self.ocupado)


# ─────────────────────────── HTML ───────────────────────────

def css(est: dict, geo: dict) -> str:
    return f"""
@font-face {{
  font-family: 'Bricolage';
  src: url('assets/fonts/BricolageGrotesque.ttf') format('truetype');
  font-weight: 200 800;
  font-display: block;
}}
* {{ margin:0; padding:0; box-sizing:border-box; }}
html, body {{ width:{geo['w']}px; height:{geo['h']}px; overflow:hidden; background:#000; }}
body {{ font-family:'Bricolage', sans-serif; -webkit-font-smoothing:antialiased; }}

/* El fondo del lienzo se ve cuando el video se achica (modo escena).
   Va como background de #root y no como capa aparte: una capa con z-index
   negativo depende del stacking context y se rompe sola al mover el video. */
#root {{
  position:relative; width:{geo['w']}px; height:{geo['h']}px; overflow:hidden;
  background-color:{est['fondo']};
  background-image:linear-gradient({est['fondo']}E6, {est['fondo']}E6),
                   url('assets/img/textura-placas.jpg');
  background-size:cover; background-position:center;
}}
#a-roll {{
  position:absolute; inset:0; width:100%; height:100%; object-fit:cover; z-index:0;
  transform-origin:50% 50%; will-change:transform;
}}

/* ── Subtítulos ─────────────────────────────────────────────── */
.sub {{
  position:absolute; left:{geo['sub_margen']}px; right:{geo['sub_margen']}px;
  top:{geo['sub_top']}px; height:{geo['sub_alto']}px;
  display:flex; align-items:center; justify-content:center;
  z-index:40; pointer-events:none;
}}
.sub-caja {{
  background:{est['placa_sub']};
  border-radius:26px;
  padding:26px 40px;
  max-width:100%;
  box-shadow:0 18px 60px rgba(0,0,0,0.45);
}}
.sub-texto {{
  font-size:{geo['sub_px']}px; font-weight:{est['peso_sub']};
  line-height:1.06; letter-spacing:{est['tracking_sub']};
  text-transform:uppercase; text-align:center;
  color:{est['tinta']}; text-wrap:balance;
}}
.sub-texto.chico {{ font-size:{geo['sub_px_chico']}px; }}

/* ── Velo: el video se sigue viendo detrás de los mockups ──────
   z-index bajo a propósito: el velo atenúa el VIDEO, no el mockup
   ni los subtítulos. Si el velo queda por encima, apaga el texto que
   justamente tiene que leerse siempre. */
.velo {{ position:absolute; inset:0; background:{est['velo']}; z-index:1; }}

/* ── Gráficos PIP: viven en la mitad del frame que libera el video ──
   Nada de color de marca: la jerarquía es por luminancia. El fondo del
   lienzo se pinta detrás del video achicado para que el corte contra el
   grafico sea limpio y no se vea el frame anterior asomando. */
.pip-fondo {{ position:absolute; inset:0; background:{est['fondo']}; z-index:0; }}
.gz {{ position:absolute; z-index:30; display:flex; flex-direction:column;
      justify-content:center; }}
/* Centrado: las fichas se centran en la zona, y con el título al ras del borde
   izquierdo el conjunto se lee desalineado. */
.gz-tit {{
  font-size:26px; font-weight:600; letter-spacing:0.20em; text-align:center;
  text-transform:uppercase; color:{est['apagado']}; margin-bottom:26px;
}}
/* El titular suelto SÍ va al ras: es un bloque de texto, no una grilla. */
.gz.izq {{ align-items:flex-start; }}
.gz.izq .gz-tit {{ text-align:left; }}

/* Grilla de logos: fichas iguales, el glifo hereda el color por currentColor */
.logo-fila {{ display:flex; gap:34px; justify-content:center; }}
.logo-fila + .logo-fila {{ margin-top:34px; }}
.logo-ficha {{
  width:172px; display:flex; flex-direction:column; align-items:center; gap:14px;
}}
.logo-caja {{
  width:150px; height:150px; border-radius:30px;
  background:{est['panel']}; border:1px solid {est['borde']};
  display:flex; align-items:center; justify-content:center;
  box-shadow:0 20px 50px rgba(0,0,0,0.45);
}}
.logo-glifo {{ width:70px; height:70px; color:{est['tinta']}; display:block; }}
.logo-nom {{
  font-size:22px; font-weight:600; color:{est['apagado']};
  letter-spacing:0.02em; text-align:center;
}}

/* Comparación: dos tarjetas que se distinguen por BRILLO, no por color.
   Con dos matices (verde/rojo) el frame se pinta y además choca con los
   logos de las cinco marcas que aparecen antes. */
.comp-preg {{
  font-size:56px; font-weight:700; color:{est['tinta']};
  letter-spacing:-0.015em; line-height:1.1; text-align:center;
  margin-bottom:30px; text-wrap:balance;
}}
.comp-fila {{ display:flex; gap:56px; justify-content:center; }}
.comp-tarj {{
  width:660px; padding:26px 34px; border-radius:26px;
  background:{est['panel']}; border:1px solid {est['borde']};
  display:flex; align-items:center; gap:26px;
  box-shadow:0 22px 60px rgba(0,0,0,0.45);
}}
.comp-tarj.apaga {{ background:rgba(18,20,24,0.72); border-color:rgba(255,255,255,0.08); }}
.comp-cara {{ width:104px; height:104px; flex:0 0 104px; color:{est['tinta']}; }}
.comp-tarj.apaga .comp-cara {{ color:{est['apagado']}; }}
.comp-txt {{ display:flex; flex-direction:column; gap:10px; }}
.comp-et {{
  font-size:21px; font-weight:600; letter-spacing:0.16em;
  text-transform:uppercase; color:{est['apagado']};
}}
.comp-dato {{ font-size:36px; font-weight:700; color:{est['tinta']}; line-height:1.05; }}
.comp-tarj.apaga .comp-dato {{ color:{est['apagado']}; }}
/* Medidor: la diferencia se ve en el LARGO, que se lee sin color */
.comp-barra {{ height:8px; border-radius:4px; background:rgba(255,255,255,0.12); width:100%; }}
.comp-barra > i {{ display:block; height:100%; border-radius:4px;
                  background:{est['tinta']}; width:0; }}
.comp-tarj.apaga .comp-barra > i {{ background:{est['apagado']}; }}

/* Ecosistema: una caja que CONTIENE a las cinco. El borde punteado dice
   "esto es un adentro" sin necesidad de una etiqueta que lo explique. */
.eco-caja {{
  border:2px dashed rgba(255,255,255,0.22); border-radius:36px;
  padding:34px 30px 30px; background:rgba(14,16,19,0.72);
  box-shadow:0 24px 70px rgba(0,0,0,0.45); position:relative;
}}
.eco-et {{
  position:absolute; top:-17px; left:50%; transform:translateX(-50%);
  background:{est['fondo']}; padding:0 18px;
  font-size:23px; font-weight:700; letter-spacing:0.22em;
  text-transform:uppercase; color:{est['tinta']}; white-space:nowrap;
}}
/* El ancho está calculado para que corten de a 3 y queden 3+2: con la zona
   entera entran 4 en la primera fila y la segunda queda con una sola,
   desbalanceada. 3*132 + 2*22 = 440. */
.eco-grilla {{ display:flex; flex-wrap:wrap; gap:22px; justify-content:center;
              max-width:440px; margin:0 auto; }}
.eco-item {{
  width:132px; height:132px; border-radius:26px;
  background:{est['panel']}; border:1px solid {est['borde']};
  display:flex; align-items:center; justify-content:center;
}}
.eco-item .logo-glifo {{ width:58px; height:58px; }}
.eco-pie {{
  margin-top:24px; text-align:center; font-size:24px; font-weight:600;
  color:{est['apagado']}; letter-spacing:0.02em;
}}

/* Titular suelto para los tramos sin gráfico */
.tit-txt {{
  font-size:62px; font-weight:700; color:{est['tinta']};
  letter-spacing:-0.015em; line-height:1.08; text-wrap:balance;
}}
.tit-sub {{
  margin-top:18px; font-size:28px; font-weight:600; color:{est['apagado']};
  letter-spacing:0.02em;
}}

/* ── Placas a pantalla completa ──────────────────────────────── */
.placa {{ position:absolute; inset:0; z-index:60; overflow:hidden; }}
.placa-fondo {{
  position:absolute; inset:0; background:{est['fondo']};
}}
.placa-textura {{
  position:absolute; inset:0;
  background-image:url('assets/img/textura-placas.jpg');
  background-size:cover; background-position:center;
  opacity:0.30; mix-blend-mode:screen;
}}
.placa-brillo {{
  position:absolute; inset:0;
  background:radial-gradient(120% 70% at 50% 30%, rgba(255,255,255,0.10), transparent 70%);
}}
/* Altura FIJA y contenido centrado dentro de la caja: así las cinco placas
   caen igual aunque el texto sea más largo o el cuerpo tipográfico distinto. */
.placa-num {{
  position:absolute; left:0; right:0; top:{geo['placa_num_top']}px;
  height:{geo['placa_num_px']}px;
  display:flex; align-items:center; justify-content:center;
  font-size:{geo['placa_num_px']}px; font-weight:{est['peso_titulo']};
  line-height:1; text-align:center; color:{est['acento']};
  letter-spacing:-0.04em;
}}
.placa-nom {{
  position:absolute; left:{geo['sub_margen']}px; right:{geo['sub_margen']}px;
  top:{geo['placa_nom_top']}px; height:{geo['placa_nom_alto']}px;
  display:flex; align-items:center; justify-content:center;
  font-size:{geo['placa_nom_px']}px; font-weight:{est['peso_titulo']};
  line-height:1.02; text-align:center; color:{est['tinta']};
  text-transform:uppercase; letter-spacing:-0.02em; text-wrap:balance;
  /* Con 3 líneas el texto se saldría de la caja y chocaría con la marca. */
  overflow:hidden;
}}
.placa-marca {{
  position:absolute; left:0; right:0; top:{geo['placa_marca_top']}px;
  font-size:{geo['placa_marca_px']}px; font-weight:500;
  text-align:center; color:{est['apagado']};
  text-transform:uppercase; letter-spacing:0.26em;
}}
.placa-linea {{
  position:absolute; left:50%; top:{geo['placa_num_top'] - 70}px;
  width:120px; height:6px; margin-left:-60px;
  background:{est['acento']}; border-radius:3px;
}}

/* ── Mockups (sobre el video atenuado) ─────────────────────────
   Capas: video 0 · velo 1 · mockup 2 · subtítulos 40 · placas 60.
   El mockup va DEBAJO de los subtítulos para que el velo no los apague;
   espacialmente no se cruzan (el mockup termina antes de la banda baja). */
.mock {{ position:absolute; inset:0; z-index:20; }}
/* La altura la pone el generador según cuántas filas tenga el bloque:
   con altura fija, un panel de 3 filas dejaba medio rectángulo vacío. */
.mock-caja {{
  position:absolute; left:{geo['mock_margen']}px; right:{geo['mock_margen']}px;
  top:{geo['mock_top']}px; z-index:2;
  background:{est['panel']}; border:2px solid {est['borde']};
  border-radius:30px; overflow:hidden;
  box-shadow:0 30px 90px rgba(0,0,0,0.55);
  display:flex; flex-direction:column;
}}
.mock-barra {{
  height:74px; flex:0 0 74px; display:flex; align-items:center; gap:12px;
  padding:0 28px; border-bottom:2px solid rgba(255,255,255,0.10);
}}
.mock-punto {{ width:14px; height:14px; border-radius:50%; background:{est['apagado']}; opacity:0.5; }}
.mock-titulo {{
  margin-left:12px; font-size:{geo['titulo_px'] - 6}px; font-weight:700;
  color:{est['apagado']}; text-transform:uppercase; letter-spacing:0.18em;
}}
.mock-cuerpo {{
  flex:1; padding:{geo['mock_pad']}px 22px;
  display:flex; flex-direction:column; gap:{geo['mock_gap']}px;
  overflow:hidden;
}}
/* Dos columnas cuando hay muchas filas: mantiene el panel bajo la línea de
   los ojos en vez de crecer hacia abajo y taparlos.
   Grid y no `flex-flow: column wrap`: el wrap depende de que la altura calce
   al píxel y con un redondeo abre una tercera columna que se sale del panel. */
.mock-cuerpo.doble {{
  display:grid; grid-template-columns:1fr 1fr;
  gap:{geo['mock_gap']}px; align-content:start;
}}
.fila {{
  display:flex; align-items:center; gap:18px;
  height:{geo['fila_alto']}px; flex:0 0 {geo['fila_alto']}px;
  padding:0 24px; border-radius:18px;
  background:rgba(255,255,255,0.05);
  font-size:{geo['fila_px']}px; font-weight:600; color:{est['tinta']};
}}
.fila-punta {{ color:{est['acento']}; font-weight:800; }}
.fila-sec {{ color:{est['apagado']}; font-weight:500; font-size:{geo['fila_px'] - 8}px; }}
.fila-ok {{
  margin-left:auto; color:{est['acento']}; font-size:{geo['fila_px'] - 10}px;
  font-weight:700; text-transform:uppercase; letter-spacing:0.12em;
}}
.term {{ font-family:'Bricolage', monospace; }}
.term .fila {{ background:rgba(0,0,0,0.45); }}
.burbuja {{
  padding:14px 22px; border-radius:18px; font-size:{int(geo['fila_px'] * 0.88)}px;
  font-weight:600; color:{est['tinta']}; line-height:1.2;
}}
.burbuja.pregunta {{ background:rgba(255,255,255,0.08); align-self:flex-start; max-width:82%; }}
.burbuja.respuesta {{
  background:{est['acento']}; color:{est['fondo']}; align-self:flex-end;
  max-width:82%; font-weight:750;
}}

/* ── Modo escena: el video achicado arriba, los gráficos abajo ──
   En este encuadre el torso llega hasta el borde inferior: no hay franja
   libre. Para meter un gráfico hay que correr el video, no superponerse. */
.escena {{
  position:absolute; left:{geo.get('graf_margen', 0)}px;
  right:{geo.get('graf_margen', 0)}px;
  top:{geo.get('graf_top', 0)}px; height:{geo.get('graf_alto', 0)}px;
  z-index:30; display:flex; align-items:stretch;
  gap:{geo.get('graf_gap', 16)}px;
}}
.chip {{
  flex:1 1 0; min-width:0;
  display:flex; flex-direction:column; align-items:center; justify-content:center;
  gap:8px; padding:16px 14px; border-radius:24px;
  background:{est['panel']}; border:2px solid {est['borde']};
  box-shadow:0 24px 70px rgba(0,0,0,0.5);
  text-align:center;
}}
/* Marca de acento: la unica mancha de color de la tarjeta. Va como un hijo mas
   de la columna (no flotando sobre el borde) para que caiga alineada con el
   texto. Los estilos que ya pintan el borde con el acento la dejan en `none`
   y no cambian en nada. */
.chip-marca {{
  display:{est.get('chip_marca', 'none')};
  width:44px; height:4px; border-radius:2px; margin-bottom:4px;
  background:{est['acento']};
}}
.chip-icono {{
  font-size:{geo.get('chip_px', 34)}px; font-weight:800; line-height:1;
  color:{est['acento']}; letter-spacing:-0.02em;
}}
.chip-txt {{
  font-size:{geo.get('chip_px', 34)}px; font-weight:750; line-height:1.06;
  color:{est['tinta']}; text-transform:uppercase; letter-spacing:-0.01em;
  text-wrap:balance;
}}
.chip-sub {{
  font-size:{geo.get('chip_sub_px', 22)}px; font-weight:500; line-height:1.1;
  color:{est['apagado']}; letter-spacing:0.10em; text-transform:uppercase;
}}
/* Panel: mismo hueco que los chips, pero una caja sola con filas adentro. */
.escena-panel {{
  flex:1 1 100%; display:flex; flex-direction:column; overflow:hidden;
  border-radius:24px; background:{est['panel']};
  border:2px solid {est['borde']}; box-shadow:0 24px 70px rgba(0,0,0,0.5);
}}
.escena-panel .mock-barra {{ height:52px; flex:0 0 52px; padding:0 22px; }}
.escena-panel .mock-cuerpo {{ padding:12px 20px; gap:10px; }}

/* ── Bot de Claude ───────────────────────────────────────────
   Sticker que ocupa la calle que deja el video achicado. La caja sale de la
   geometría (bot_left/bot_top/bot_w/bot_h) y un control la valida contra la
   banda de subtítulos: aquí no hay posiciones a ojo. z-index 35: por encima
   del video y por debajo del subtítulo, así nunca puede tapar texto. */
.bot {{
  position:absolute; left:{geo.get('bot_left', 0)}px; top:{geo.get('bot_top', 0)}px;
  width:{geo.get('bot_w', 0)}px; height:{geo.get('bot_h', 0)}px;
  z-index:35; pointer-events:none;
}}
/* La luz lo despega del fondo: es el único lugar donde el acento se ve en
   grande, y va difuminado para que sume calor sin pintar el frame. */
.bot-luz {{
  position:absolute; left:-22%; top:-22%; width:144%; height:144%;
  background:radial-gradient(50% 50% at 50% 52%,
             {rgba(est['acento'], 0.30)}, transparent 68%);
}}
.bot-img {{
  position:absolute; inset:0; width:100%; height:100%; object-fit:contain;
  filter:drop-shadow(0 26px 46px rgba(0,0,0,0.6));
}}

/* ── Hook tipográfico (en la banda libre, sobre el video) ────── */
.hook {{
  position:absolute; left:{geo['sub_margen']}px; right:{geo['sub_margen']}px;
  top:{geo['hook_top']}px; height:{geo['hook_alto']}px;
  z-index:45; display:flex; flex-direction:column;
  align-items:center; justify-content:center; gap:6px;
}}
.hook-l1, .hook-l2 {{
  display:block; font-size:{geo['placa_nom_px'] + 34}px; font-weight:800;
  line-height:0.98; letter-spacing:-0.03em; text-transform:uppercase;
  text-align:center;
}}
.hook-l1 {{ color:{est['tinta']}; }}
.hook-l2 {{ color:{est['acento']}; }}
.hook-l3 {{
  display:block; margin-top:14px; padding:12px 24px; border-radius:16px;
  background:{est['placa_sub']};
  font-size:{geo['placa_marca_px']}px; font-weight:600; color:{est['tinta']};
  text-transform:uppercase; letter-spacing:0.16em; text-align:center;
}}

/* ── Medidor: la barra que se vacia, a pantalla completa ───────
   Ocupa el frame entero a proposito: es el unico momento del hook donde el
   grafico ES el plano y la cara no esta. La cifra no se anima con un contador
   (haria falta un plugin y el render tiene que ser identico frame a frame):
   son N cifras apiladas en el mismo lugar y solo una esta encendida. */
.medidor {{ position:absolute; inset:0; z-index:60; overflow:hidden; }}
.med-caja {{
  position:absolute; left:240px; right:240px; top:50%;
  transform:translateY(-50%);
  display:flex; flex-direction:column; align-items:center;
}}
.med-et {{
  font-size:34px; font-weight:600; letter-spacing:0.32em;
  text-transform:uppercase; color:{est['apagado']};
}}
.med-cifra {{ position:relative; width:100%; height:236px; margin:10px 0 30px; }}
.med-num {{
  position:absolute; inset:0; opacity:0;
  display:flex; align-items:center; justify-content:center;
  font-size:216px; font-weight:800; line-height:1; letter-spacing:-0.05em;
  color:{est['acento']}; font-variant-numeric:tabular-nums;
}}
.med-num em {{
  font-style:normal; font-size:92px; font-weight:700;
  color:{est['apagado']}; margin-left:14px; align-self:center;
}}
.med-pista {{
  width:100%; height:54px; border-radius:27px;
  background:rgba(255,255,255,0.08); border:1px solid {est['borde']};
  overflow:hidden;
}}
.med-pista > i {{
  display:block; height:100%; width:100%; border-radius:27px;
  background:linear-gradient(90deg, {est['acento']}, #E9A88E);
}}
.med-pie {{
  margin-top:34px; font-size:36px; font-weight:700; color:{est['tinta']};
  letter-spacing:-0.01em; text-align:center; text-wrap:balance;
}}

/* ── Modelos: fichas en fila, el logo adentro de la ficha ──────
   Distinta de `logos` a proposito: alla la caja del glifo y el nombre son dos
   piezas sueltas; aquí es una sola ficha, que es lo que se lee como "tarjeta". */
.mod-fila {{ display:flex; gap:26px; justify-content:center; }}
.mod-tarj {{
  width:224px; padding:24px 16px 24px; border-radius:28px;
  background:{est['panel']}; border:1px solid {est['borde']};
  display:flex; flex-direction:column; align-items:center; gap:18px;
  box-shadow:0 22px 60px rgba(0,0,0,0.45);
}}
.mod-tab {{
  display:{est.get('chip_marca', 'none')};
  width:46px; height:4px; border-radius:2px; background:{est['acento']};
}}
.mod-tarj .logo-glifo {{ width:76px; height:76px; }}
.mod-nom {{
  font-size:28px; font-weight:750; color:{est['tinta']};
  letter-spacing:-0.01em; text-align:center;
}}

/* ── Puntos: lista numerada sin caja ───────────────────────────
   Sin recuadro y en columna, para que no se lea como otra grilla de tarjetas
   apenas dos bloques despues de los chips. */
.pt-lista {{ display:flex; flex-direction:column; gap:30px; width:100%; }}
.pt-fila {{ display:flex; align-items:flex-start; gap:22px; }}
.pt-n {{
  font-size:62px; font-weight:800; line-height:0.86; color:{est['acento']};
  letter-spacing:-0.05em; min-width:74px; font-variant-numeric:tabular-nums;
}}
.pt-txt {{
  font-size:42px; font-weight:700; color:{est['tinta']}; line-height:1.08;
  letter-spacing:-0.015em; padding-top:4px; text-wrap:balance;
}}

/* ── Chapa del link: se apoya sobre el video, no lo mueve ──────
   El CTA del grupo privado se dice a camara y ahi el sujeto no se toca: la
   chapa vive en la columna libre de la izquierda y bien abajo, que es donde
   esta la descripcion en YouTube. z-index 45: encima del video, debajo de
   cualquier placa a pantalla completa. */
.flecha {{
  position:absolute; left:{geo.get('flecha_left', 0)}px;
  top:{geo.get('flecha_top', 0)}px; width:{geo.get('flecha_w', 0)}px;
  height:{geo.get('flecha_h', 0)}px; z-index:45; pointer-events:none;
}}
.fl-pill {{
  width:100%; height:100%; border-radius:50px; padding:0 30px;
  background:{est['placa_sub']}; border:1px solid {est['borde']};
  display:flex; align-items:center; gap:18px;
  box-shadow:0 18px 50px rgba(0,0,0,0.5);
}}
.fl-glifo {{ width:40px; height:40px; flex:0 0 40px; color:{est['acento']}; }}
.fl-txt {{
  font-size:24px; font-weight:750; color:{est['tinta']};
  text-transform:uppercase; letter-spacing:0.12em; line-height:1.05;
}}
"""


def esc(t: str) -> str:
    return escape(str(t), quote=True)


TECNICAS_PIP = ("logos", "comparacion", "ecosistema", "titular",
                "modelos", "puntos")

# Tapan el frame entero: no conviven con nada y cubren la banda de subtitulos.
TECNICAS_PLENAS = ("placa", "cierre", "medidor")

# No mueven el video ni tapan nada: se apoyan encima del a-roll a pantalla
# completa. Existen para los tramos donde la cara NO se toca.
TECNICAS_ENCIMA = ("flecha",)


def zona_pip(geo: dict, destino: str) -> dict:
    """Traduce un destino del video a lo que necesita el tween, y lo controla.

    En `visuales.json` se declara DONDE va el video ("derecha"), no un
    `transform`. El corrimiento sale de la geometria: un transform de GSAP mueve
    el CENTRO, asi que dx/dy son la distancia entre el centro de la caja pedida
    y el centro del lienzo. Escrito a mano se equivoca por decenas de pixeles y
    el video queda desalineado con el grafico de al lado.

    Y se verifica: si la caja declarada no mide lo mismo que el video escalado,
    el rectangulo libre esta mal calculado y el grafico se le monta encima.
    """
    pips = geo.get("pip") or {}
    if destino not in pips:
        die(f"Destino de video '{destino}' desconocido. Hay: {sorted(pips)}")
    p = pips[destino]
    s = p["escala"]
    x, y, w, h = p["caja"]
    esperado_w, esperado_h = geo["w"] * s, geo["h"] * s
    if abs(esperado_w - w) > 2 or abs(esperado_h - h) > 2:
        die(f"El destino '{destino}' declara una caja de {w}x{h} px, pero a escala "
            f"{s} el video mide {esperado_w:.0f}x{esperado_h:.0f}. Corrige la "
            f"geometría: con la caja mal, la zona libre también está mal.")
    lx, ly, lw, lh = p["libre"]
    if lx + lw > geo["w"] or ly + lh > geo["h"]:
        die(f"La zona libre de '{destino}' se sale del lienzo.")
    # Solape entre el video y la zona del grafico: si existe, el grafico se
    # dibuja encima del video en vez de al lado.
    sx = max(0, min(x + w, lx + lw) - max(x, lx))
    sy = max(0, min(y + h, ly + lh) - max(y, ly))
    if sx > 0 and sy > 0:
        die(f"En '{destino}' el video ({x},{y},{w},{h}) y la zona del gráfico "
            f"({lx},{ly},{lw},{lh}) se pisan {sx}x{sy} px.")
    return {"escala": s, "dx": round(x + w / 2 - geo["w"] / 2, 1),
            "dy": round(y + h / 2 - geo["h"] / 2, 1),
            "libre": p["libre"]}


def svg_cara(animo: str) -> str:
    """Las dos caras de la comparacion, dibujadas aquí y no bajadas de ningun lado.

    Un set de iconos de terceros trae su propio estilo y su propia licencia; dos
    trazos de SVG no. Y hereda `currentColor`, asi que la tarjeta apagada apaga
    tambien la cara sin tener que mantener dos archivos.
    """
    base = ('<svg class="comp-cara" viewBox="0 0 48 48" fill="none" '
            'stroke="currentColor" stroke-width="2.4" stroke-linecap="round" '
            'aria-hidden="true">'
            '<circle cx="24" cy="24" r="19"/>'
            '<circle cx="17.5" cy="20" r="1.6" fill="currentColor" stroke="none"/>'
            '<circle cx="30.5" cy="20" r="1.6" fill="currentColor" stroke="none"/>')
    if animo == "frustrado":
        # Boca hacia abajo y cejas caidas hacia adentro.
        return base + ('<path d="M16 33c2.6-3.4 5.4-5 8-5s5.4 1.6 8 5"/>'
                       '<path d="M13.5 14.6l6 2.4"/><path d="M34.5 14.6l-6 2.4"/>'
                       '</svg>')
    # Boca hacia arriba, sin cejas: la cara relajada no necesita marcarlas.
    return base + '<path d="M16 28c2.6 3.6 5.4 5.4 8 5.4s5.4-1.8 8-5.4"/></svg>'


def svg_flecha() -> str:
    """La flecha que apunta a la descripcion. Dibujada aquí, como las caras.

    Un glifo de texto ("↓") depende de que la tipografia lo traiga y Bricolage
    es variable: si falta, el navegador cae en otra fuente y el rotulo entero
    cambia de aire. Dos trazos de SVG heredan `currentColor` y no dependen de
    nada.
    """
    return ('<svg class="fl-glifo" viewBox="0 0 24 24" fill="none" '
            'stroke="currentColor" stroke-width="2.6" stroke-linecap="round" '
            'stroke-linejoin="round" aria-hidden="true">'
            '<path d="M12 4v14"/><path d="M5.5 12.5L12 19l6.5-6.5"/></svg>')


def svg_logo(nombre: str) -> str:
    """Mete el SVG del logo INLINE, sin el envoltorio ni el color de origen.

    Como `<img>` no se puede repintar sin un filtro (y un filtro sobre un glifo
    fino lo ensucia); inline, el path hereda `currentColor` y sale del color
    neutro que le pone el CSS. Ademas el render no depende de que el navegador
    resuelva un archivo suelto.
    """
    ruta = PROY / "assets" / "img" / "logos" / f"{nombre}.svg"
    if not ruta.exists():
        die(f"Falta el logo {ruta}. Bájalo a assets/img/logos/.")
    bruto = ruta.read_text(encoding="utf-8")
    m = re.search(r'viewBox="([^"]+)"', bruto)
    if not m:
        die(f"{ruta.name} no declara viewBox: no se puede escalar sin deformarlo.")
    cuerpo = re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", bruto, flags=re.S).strip()
    if "<path" not in cuerpo and "<circle" not in cuerpo and "<polygon" not in cuerpo:
        die(f"{ruta.name} no tiene ningún trazo dibujable.")
    return (f'<svg class="logo-glifo" viewBox="{m.group(1)}" '
            f'fill="currentColor" aria-hidden="true">{cuerpo}</svg>')


def pico_db(video: Path) -> float:
    """Pico de la voz del corte, en dBFS. Sale de medir, no de suponer."""
    proc = run(["ffmpeg", "-i", str(video), "-af", "volumedetect", "-f", "null", "-"])
    for linea in (proc.stderr or "").splitlines():
        if "max_volume:" in linea:
            return float(linea.split("max_volume:")[1].replace("dB", "").strip())
    die(f"No pude medir el nivel de audio de {video.name}.")


def escalar_sfx(video: Path) -> tuple[dict, float, float]:
    """Baja los efectos hasta quedar debajo de la voz de ESTE crudo.

    Los volumenes de SFX estaban fijos. Con una voz grabada baja, el whoosh
    picaba mas fuerte que la persona hablando: se oia el efecto y no lo que
    decia. Ahora el volumen de referencia es el pico medido del corte.
    """
    voz = pico_db(video)
    techo = voz - SFX_BAJO_LA_VOZ_DB          # dBFS al que puede picar el mas fuerte
    mas_fuerte = max(v for _, _, v in SFX.values())
    factor = (10 ** (techo / 20.0)) / mas_fuerte
    ajustados = {k: (a, d, round(v * factor, 4)) for k, (a, d, v) in SFX.items()}
    return ajustados, voz, factor


def _wav_16k(entrada: Path, destino: Path) -> list[float]:
    """Muestras mono 16 kHz de un archivo cualquiera."""
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(entrada),
         "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(destino)])
    import array
    import wave as _w
    with _w.open(str(destino), "rb") as wf:
        d = array.array("h")
        d.frombytes(wf.readframes(wf.getnframes()))
    return d


def _rms_db(m, a: int = 0, b: int | None = None) -> float:
    b = len(m) if b is None else min(b, len(m))
    a = max(0, a)
    if b <= a:
        return -120.0
    suma = 0.0
    for i in range(a, b):
        suma += float(m[i]) * m[i]
    r = (suma / (b - a)) ** 0.5
    return 20.0 * math.log10(r / 32768.0) if r > 0 else -120.0


def nivelar_efectos(video: Path, efectos: list, sfx: dict) -> tuple[dict, list]:
    """Volumen de CADA efecto para que no tape la voz mientras suena.

    `escalar_sfx` iguala picos, que es lo correcto para un transitorio. Un
    sonido sostenido con el pico igualado igual queda por encima de la voz en
    sonoridad, porque el RMS de la voz esta ~20 dB debajo de su pico y el de un
    golpe de bajo, a un par de dB. Aquí se mide el RMS de cada efecto y el de la
    voz EN LA VENTANA donde va a sonar, y se baja el que se pase del techo.

    La referencia nunca es el silencio: si el efecto cae en una pausa, se usa el
    nivel de la voz hablando menos 6 dB, para no apagarlo por caer en un hueco.
    """
    tmp = WORK / "audio" / "nivel"
    tmp.mkdir(parents=True, exist_ok=True)
    voz = _wav_16k(video, tmp / "voz.wav")
    sr = 16000
    hablando = _rms_db(voz)                      # nivel de referencia del corte
    piso = hablando - 6.0

    rms_efecto: dict[str, float] = {}
    ajustes = []
    volumenes: dict[int, float] = {}
    for i, (nombre, t, _track) in enumerate(efectos):
        arch, dur, vol = sfx[nombre]
        if nombre not in rms_efecto:
            rms_efecto[nombre] = _rms_db(_wav_16k(PROY / arch, tmp / f"{nombre}.wav"))
        # RMS del efecto tal como va a sonar, con el volumen que trae.
        e_db = rms_efecto[nombre] + 20.0 * math.log10(max(vol, 1e-6))
        v_db = max(_rms_db(voz, int(t * sr), int((t + dur) * sr)), piso)
        exceso = e_db - (v_db + SFX_SOBRE_LA_VOZ_RMS_DB)
        if exceso > 0.05:
            nuevo = round(vol * 10 ** (-exceso / 20.0), 4)
            volumenes[i] = nuevo
            ajustes.append({"efecto": nombre, "t": t,
                            "rms_efecto_db": round(e_db, 1),
                            "rms_voz_db": round(v_db, 1),
                            "exceso_db": round(exceso, 1),
                            "volumen": nuevo, "volumen_previo": vol})
        else:
            volumenes[i] = vol
    return volumenes, ajustes


def lufs(entrada: Path, dur: float | None = None) -> float:
    """Sonoridad integrada (EBU R128) en LUFS.

    Distinto de `pico_db()`: esta medida trae gating, o sea que descarta lo que
    esta por debajo del umbral. Para una voz con pausas es la unica medida
    honesta: el pico lo fija un golpe de consonante y la media global la
    hunden los silencios.
    """
    cmd = ["ffmpeg", "-hide_banner"]
    if dur is not None:
        cmd += ["-t", f"{dur:.3f}"]
    cmd += ["-i", str(entrada), "-af", "ebur128=framelog=quiet", "-f", "null", "-"]
    proc = run(cmd)
    valor = None
    for linea in (proc.stderr or "").splitlines():
        t = linea.strip()
        if t.startswith("I:") and "LUFS" in t:
            valor = float(t.split("I:")[1].replace("LUFS", "").strip())
    if valor is None:
        die(f"No pude medir la sonoridad de {entrada.name}.")
    return valor


def preparar_cama(cfg: dict, video: Path, dur_video: float) -> dict:
    """Recorta la musica al largo del video, le hornea los fundidos y calcula
    su volumen contra la voz de ESTE corte.

    El asset original no se toca: la cama preparada se genera al lado y se
    rehace en cada build (por eso esta gitignoreada, como cualquier derivado).
    Los fundidos van horneados con ffmpeg y no puestos en el runtime: asi el
    nivel que se mide es el que suena, y el render sale igual en cualquier
    maquina.

    Igual que con los efectos, el volumen NO se escribe en visuales.json: se
    calcula. Un numero a mano vale solo para el crudo con el que se probo.
    """
    fuente = PROY / cfg["archivo"]
    if not fuente.exists():
        die(f"Falta la musica: {fuente}")
    desde = float(cfg.get("desde", 0))
    largo = float(ffprobe(fuente)["format"]["duration"])
    if desde + dur_video > largo + 0.05:
        die(f"La musica dura {largo:.1f}s y desde {desde:.1f}s no alcanza para "
            f"cubrir los {dur_video:.1f}s del video.")

    cama = fuente.with_name("_cama.mp3")
    fade_out_desde = max(0.0, dur_video - MUSICA_FADE_OUT)
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-ss", f"{desde:.3f}", "-t", f"{dur_video:.3f}", "-i", str(fuente),
         "-af", (f"afade=t=in:st=0:d={MUSICA_FADE_IN},"
                 f"afade=t=out:st={fade_out_desde:.3f}:d={MUSICA_FADE_OUT}"),
         "-c:a", "libmp3lame", "-b:a", "192k", str(cama)])

    voz_lufs = lufs(video)
    cama_lufs = lufs(cama)
    objetivo = voz_lufs - MUSICA_BAJO_LA_VOZ_LU
    ganancia_db = objetivo - cama_lufs
    volumen = round(10 ** (ganancia_db / 20.0), 5)
    return {
        "archivo": f"{cfg['archivo'].rsplit('/', 1)[0]}/{cama.name}",
        "fuente": cfg["archivo"], "desde": desde,
        "voz_lufs": voz_lufs, "cama_lufs": cama_lufs,
        "separacion_lu": MUSICA_BAJO_LA_VOZ_LU,
        "objetivo_lufs": round(objetivo, 1),
        "ganancia_db": round(ganancia_db, 1), "volumen": volumen,
        "fade_in": MUSICA_FADE_IN, "fade_out": MUSICA_FADE_OUT,
    }


def corregir(txt: str) -> str:
    """Arregla en pantalla las marcas que el ASR escribe como suenan."""
    nucleo = txt.strip(".,;:!?¿¡\"'()…")
    fijo = CORRECCIONES.get(normalizar(nucleo))
    return txt.replace(nucleo, fijo) if fijo else txt


def anclar(palabras: list[dict], wi: int, wf: int, clave: str) -> float:
    """Instante de la palabra de la ventana que mejor coincide con `clave`.

    Los gráficos entran cuando se dice la palabra, no en un tiempo escrito a
    mano: el ancla se busca en la transcripción del video ya cortado.
    """
    objetivo = normalizar(clave)
    mejor, mejor_s = None, 0.0
    for i in range(wi, wf + 1):
        s = SequenceMatcher(None, objetivo, normalizar(palabras[i]["text"])).ratio()
        if s > mejor_s:
            mejor, mejor_s = i, s
    if mejor is None or mejor_s < 0.70:
        dicho = " ".join(palabras[k]["text"] for k in range(wi, wf + 1))
        die(f"No encontré la palabra ancla '{clave}' en el tramo. Se dice: «{dicho}»")
    return round(palabras[mejor]["start"], 3)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--estilo", default=ESTILO, choices=sorted(ESTILOS))
    # Una cama de musica tapa los controles que miden audio: el mapa de habla
    # colapsa a un solo tramo y el verificador del entregable re-transcribe con
    # la musica encima. Con este flag se arma el MISMO HTML sin la cama, se
    # renderiza aparte y se verifica sobre la voz aislada.
    ap.add_argument("--sin-musica", action="store_true",
                    help="omite la cama de musica (build de verificacion)")
    # Un hook que ya viene editado y se publica en un feed donde el texto lo
    # ponen los graficos, no la banda de subtitulos. Sin subtitulos el control
    # de cobertura pierde sentido (solo quedan los visuales, y hay un bloque por
    # linea, asi que cubriria siempre), y por eso se declara NO APLICABLE en vez
    # de dejarlo pasar como si hubiera aprobado.
    ap.add_argument("--sin-subtitulos", action="store_true",
                    help="no genera la banda de subtítulos")
    # Los efectos entran solos con cada gráfico y suman producción, pero en una
    # pieza donde lo único que se pidió es la animación son una decisión que no
    # está tomada. Con este flag la mezcla queda con la voz sola.
    ap.add_argument("--sin-efectos", action="store_true",
                    help="no agrega efectos de sonido a los gráficos")
    args = ap.parse_args()
    est = ESTILOS[args.estilo]

    # ── Formato: se mide, no se pregunta ──
    info = read_json(WORK / "source_info.json")
    orient = info["decision"]["orientacion"]
    geo = dict(GEOMETRIAS[orient])

    for falta, como in [(WORK / "transcript" / "words_final.json", "lo escribe verify_cut.py (con guion) o "
                         "verify_frases.py --guardar work/transcript/words_final.json (sin guion)"),
                        (WORK / "guion-final.txt", "una línea por frase con lo que quedó en el corte (con guion, "
                         "el guion; sin guion, se escribe desde frases_crudo.py)"),
                        (PROY / "visuales.json", "los gráficos de esta pieza: se arma copiando "
                         "composicion/visuales.ejemplo.json")]:
        if not falta.exists():
            die(f"Falta {falta}: {como}.")
    datos = read_json(WORK / "transcript" / "words_final.json")
    lineas = [s.strip() for s in (WORK / "guion-final.txt").read_text(encoding="utf-8").splitlines()
              if s.strip() and not s.strip().startswith("#")]
    conf = read_json(PROY / "visuales.json")
    visuales = conf["bloques"]
    musica_cfg = conf.get("musica")

    # El encuadre es del PLANO, no del formato: dos crudos horizontales pueden
    # tener la cara en alturas distintas. La geometría trae el encuadre medido
    # por defecto; una pieza filmada en otro plano declara el suyo y dice de
    # dónde salió. Sin `origen` no se acepta: un rango sin medición atrás es un
    # número inventado.
    enc = conf.get("encuadre")
    if enc:
        if not enc.get("origen"):
            die("visuales.json declara un encuadre propio sin 'origen'. "
                "Pon el archivo donde se midió.")
        geo["no_tapar"] = [tuple(z) for z in enc["no_tapar"]]
        geo["origen"] = enc["origen"]

    if not VIDEO.exists():
        die(f"Falta {VIDEO}. Copia output/reel_cortado.mp4 a composicion/")
    dur_video = round(float(ffprobe(VIDEO)["format"]["duration"]), 3)

    # Los timestamps tienen que venir del MISMO video que se va a componer.
    # Si no, la composición se arma con los tiempos de otro corte y todos los
    # subtítulos quedan corridos sin que nada lo note.
    if isinstance(datos, dict):
        palabras = datos["words"]
        origen = datos.get("origen", {})
        import hashlib
        h = hashlib.sha256(VIDEO.read_bytes()).hexdigest()[:16]
        if origen.get("sha256_16") and origen["sha256_16"] != h:
            die(f"words_final.json salió de otro video.\n"
                f"       transcripción: {origen.get('video')} sha {origen['sha256_16']} "
                f"({origen.get('duracion_s')}s)\n"
                f"       a componer   : {VIDEO.name} sha {h} ({dur_video}s)\n"
                f"       Corre: python scripts/verify_cut.py (con guion) o verify_frases.py --guardar (sin guion)")
    else:
        die("words_final.json está en el formato viejo, sin registro de origen. "
            "Corre: python scripts/verify_cut.py (con guion) o verify_frases.py --guardar (sin guion)")

    # Las marcas mal oídas se arreglan aquí, sobre la transcripción del cortado,
    # que es de donde salen los subtítulos. Los tiempos no se tocan.
    for w in palabras:
        w["text"] = corregir(w["text"])

    ventanas = ventanas_de_lineas(palabras, lineas)
    por_linea = {v["linea"]: v for v in ventanas}

    # ── Ventanas de cada bloque visual, derivadas de las palabras ──
    bloques = []
    for b in visuales:
        v = por_linea.get(b["linea"])
        if v is None:
            die(f"El bloque '{b['id']}' apunta a la línea {b['linea']}, que no existe.")
        wi, wf = v["palabra_ini"], v["palabra_fin"]
        rango = b.get("palabras")
        if rango:
            a = wi + (rango[0] or 0)
            f = wf if rango[1] is None else min(wf, wi + rango[1] - 1)
            if a > f:
                die(f"El bloque '{b['id']}' tiene un rango de palabras vacío.")
            wi, wf = a, f
        bloques.append({
            **b,
            "start": round(palabras[wi]["start"], 3),
            "end": round(palabras[wf]["end"], 3),
            "palabra_ini": wi, "palabra_fin": wf,
        })
    bloques.sort(key=lambda b: b["start"])

    # El último bloque llega hasta el final del render SOLO si ya no queda nada
    # por decir. La regla existe para no dejar unas décimas de A-roll pelado al
    # cerrar (en un reel que loopea, eso es un pinchazo visible en cada vuelta).
    # Pero estiraba SIEMPRE, y así se comía un cierre en cámara deliberado: si
    # el bloque corta antes de la última palabra hablada, el A-roll del final no
    # es un sobrante, es la decisión de terminar en la cara con su subtítulo.
    # El criterio es la intención, no un umbral: ¿cubre la última palabra?
    if bloques and bloques[-1]["end"] < dur_video:
        if bloques[-1]["palabra_fin"] >= len(palabras) - 1:
            bloques[-1]["end"] = dur_video

    # ── Control 1: alternancia de técnica ──
    # Cuenta la variante, no solo la técnica: dos escenas seguidas con el mismo
    # modo se ven igual aunque el contenido cambie.
    def firma(b: dict) -> str:
        return b["tecnica"] + (f":{b['modo']}" if b.get("modo") else "")

    for a, b in zip(bloques, bloques[1:]):
        if firma(a) == firma(b):
            die(f"Dos bloques seguidos usan la misma técnica '{firma(a)}': "
                f"'{a['id']}' y '{b['id']}'. Cambia uno en visuales.json.")

    # ── Control 2: dos visuales a pantalla completa no conviven ──
    ocupan = [b for b in bloques if b["tecnica"] != "tipografia"]
    for a, b in zip(ocupan, ocupan[1:]):
        if b["start"] < a["end"] - 1e-6:
            die(f"Los visuales '{a['id']}' ({a['start']:.2f}-{a['end']:.2f}s) y "
                f"'{b['id']}' ({b['start']:.2f}-{b['end']:.2f}s) se pisan. "
                f"Ajusta 'palabras' en visuales.json.")

    # Los que tapan la banda de subtítulos: placas/cierre (todo) y el hook
    # (ocupa exactamente esa banda).
    tapones = [(b["start"], b["end"]) for b in bloques
               if b.get("pantalla_completa") or b["tecnica"] == "tipografia"
               or b["tecnica"] in TECNICAS_PLENAS]

    # ── Subtítulos, recortados contra los tapones (recortar, no descartar) ──
    grupos = [{**g, "linea": v["linea"]}
              for v in ventanas
              for g in agrupar_subtitulos(palabras, v["palabra_ini"], v["palabra_fin"])]
    # El vecino es un límite igual que un tapón: dos cajas de subtítulo a la vez
    # caen una encima de la otra y se leen como una sola ilegible. Antes solo se
    # miraban los tapones y un grupo cortito se estiraba encima del siguiente.
    vecinos = [(g["start"], g["end"]) for g in grupos]

    subs, recortes = [], 0
    for gi, g in enumerate([] if args.sin_subtitulos else grupos):
        trozos = restar((g["start"], g["end"]), tapones)
        if len(trozos) != 1 or abs(trozos[0][0] - g["start"]) > 1e-6 \
                or abs(trozos[0][1] - g["end"]) > 1e-6:
            recortes += 1
        limites = tapones + [iv for j, iv in enumerate(vecinos) if j != gi]
        # Un trozo demasiado corto NO se descarta: descartarlo apaga el riel a
        # mitad de frase. Se estira hasta MIN_SUB con el aire que haya después
        # y, si no alcanza, con el de antes: hasta donde empiece lo que sigue
        # o termine lo anterior, nunca por encima.
        for a, b in trozos:
            if b - a < MIN_SUB:
                techo = min((ta for ta, _ in limites if ta >= b - 1e-6),
                            default=b + MIN_SUB)
                b = min(b + (MIN_SUB - (b - a)), techo)
            if b - a < MIN_SUB:
                piso = max((tb for _, tb in limites if tb <= a + 1e-6), default=0.0)
                a = max(a - (MIN_SUB - (b - a)), piso, 0.0)
            if b - a < 0.12:      # ni estirando entra: es un resto, no un subtítulo
                continue
            subs.append({"indices": g["indices"], "start": round(a, 3),
                         "end": round(b, 3), "linea": g["linea"]})

    # ── Control 3b: dos subtítulos no pueden estar en pantalla a la vez ──
    for a, b in zip(subs, subs[1:]):
        if b["start"] < a["end"] - 1e-6:
            die(f"Dos subtítulos se pisan: {a['start']:.3f}-{a['end']:.3f}s y "
                f"{b['start']:.3f}-{b['end']:.3f}s. Se leerían uno encima del otro.")

    # ── Control 3: ninguna palabra sin subtítulo ni visual que la reemplace ──
    # OJO: solo cuentan los visuales que TAPAN la banda de subtítulos (los de
    # pantalla completa y el hook). Un panel pegado arriba del frame no "cubre"
    # una palabra que se dice abajo. Contar todos los bloques haría el control
    # tautológico: como hay un bloque por línea, la unión cubriría siempre todo
    # y el control no podría fallar nunca.
    # Sin subtítulos el control no puede evaluarse: quedarían solo los visuales,
    # y como hay un bloque por línea la unión cubre todo siempre. Se declara NO
    # APLICABLE: aprobar en falso es peor que no correrlo.
    cubiertas = [(s["start"], s["end"]) for s in subs] + tapones
    huerfanas = []
    if not args.sin_subtitulos:
        for i, w in enumerate(palabras):
            medio = (w["start"] + w["end"]) / 2.0
            if not any(a - 0.02 <= medio <= b + 0.02 for a, b in cubiertas):
                huerfanas.append({"i": i, "texto": w["text"], "start": w["start"]})
        if huerfanas:
            det = ", ".join(f"'{h['texto']}' @{h['start']:.2f}s" for h in huerfanas[:12])
            die(f"{len(huerfanas)} palabra(s) quedan sin subtítulo ni visual encima: {det}")

    # ── Control 4: la banda de subtítulos NO pisa una zona intocable ──
    # `no_tapar` estaba declarado y nunca se leía: configuración muerta que da
    # falsa seguridad. Aquí se evalúa de verdad contra la geometría real.
    # Se evalúan las DOS posiciones: la de pantalla completa y la de escena.
    # Comprobar solo una deja la otra sin control, que es como se cuela un
    # subtítulo encima de la cara.
    # Sin subtítulos no hay banda que ubicar: el control no se puede evaluar y
    # se declara NO APLICABLE, igual que el de cobertura. Correrlo igual sería
    # medir dónde caería una caja que no existe: y con un encuadre más cerrado
    # que el de la geometría por defecto, frenaría el build por un choque
    # imaginario.
    posiciones = [] if args.sin_subtitulos else [("pantalla completa", geo["sub_top"])]
    if posiciones and any(b["tecnica"] == "escena" for b in bloques):
        posiciones.append(("escena", geo["esc_sub_top"]))

    choques = []
    for etiqueta, top in posiciones:
        sub_a, sub_b = top, top + geo["sub_alto"]
        if sub_b > geo["h"]:
            choques.append(f"en {etiqueta} los subtítulos ({sub_a}-{sub_b}px) se salen "
                           f"del frame ({geo['h']}px)")
        for nombre, ini, fin in geo["no_tapar"]:
            za, zb = ini * geo["h"], fin * geo["h"]
            solape = max(0.0, min(sub_b, zb) - max(sub_a, za))
            if solape > 0:
                choques.append(f"en {etiqueta} los subtítulos ({sub_a}-{sub_b}px) pisan "
                               f"{solape:.0f}px de la zona '{nombre}' ({za:.0f}-{zb:.0f}px)")
    # En escena el subtítulo tampoco puede caer sobre la franja de gráficos.
    if len(posiciones) > 1:
        sub_b = geo["esc_sub_top"] + geo["sub_alto"]  # noqa: E501
        if sub_b > geo["graf_top"]:
            choques.append(f"en escena los subtítulos llegan a {sub_b}px y la franja de "
                           f"gráficos arranca en {geo['graf_top']}px")
    if choques:
        die("La banda de subtítulos cae sobre una zona que no se puede tapar: "
            + "; ".join(choques))

    # ── Control 4b: la caja del bot no pisa texto ni se sale del frame ──
    # El bot se apoya sobre el video a propósito, pero no puede caer sobre el
    # subtítulo ni sobre la franja de gráficos: ahí hay texto que tiene que
    # leerse siempre. Se evalúa contra la geometría, no contra una captura.
    if any(b.get("bot") for b in bloques):
        for k in ("bot_left", "bot_top", "bot_w", "bot_h"):
            if k not in geo:
                die(f"Un bloque declara un bot pero la geometría '{orient}' no "
                    f"define '{k}'. Sin caja no hay dónde ponerlo.")
        bx, by = geo["bot_left"], geo["bot_top"]
        bx2, by2 = bx + geo["bot_w"], by + geo["bot_h"]
        if bx < 0 or by < 0 or bx2 > geo["w"] or by2 > geo["h"]:
            die(f"La caja del bot ({bx}-{bx2} × {by}-{by2}) se sale del lienzo "
                f"{geo['w']}x{geo['h']}.")
        zonas = [("banda de subtítulos en escena", geo["esc_sub_top"],
                  geo["esc_sub_top"] + geo["sub_alto"]),
                 ("franja de gráficos", geo["graf_top"],
                  geo["graf_top"] + geo["graf_alto"])]
        for nombre, za, zb in zonas:
            if by < zb and by2 > za:
                die(f"La caja del bot ({by}-{by2}px) pisa la {nombre} "
                    f"({za}-{zb}px). Muévela en la geometría.")

    # Los mockups sí tapan al sujeto: son cutaways y es deliberado. No frena el
    # build, pero se mide y se deja escrito cuánto tapan, para que sea una
    # decisión visible y no un accidente.
    mock_a, mock_b = geo["mock_top"], geo["mock_top"] + geo["mock_alto"]
    invasion = []
    for nombre, ini, fin in geo["no_tapar"]:
        za, zb = ini * geo["h"], fin * geo["h"]
        solape = max(0.0, min(mock_b, zb) - max(mock_a, za))
        if solape > 0:
            invasion.append({"zona": nombre, "px": round(solape),
                             "porcentaje_de_la_zona": round(100 * solape / (zb - za), 1)})

    # ── Control 5: contraste ──
    filas_contraste = revisar_contraste(est)
    malos = [f for f in filas_contraste if not f["pasa_AA_normal"]]
    if malos:
        det = "; ".join(f"{m['elemento']} sobre {m['sobre']}: {m['ratio']}:1" for m in malos)
        die(f"El contraste no llega a 4.5:1 en: {det}. Ajusta el estilo '{args.estilo}'.")

    # ── Entrada de los gráficos PIP ──
    # Aquí los elementos NO se anclan a una palabra: cinco logos de marcas que la
    # frase no nombra una por una no tienen palabra a la cual engancharse, y
    # forzarlo obligaría a inventar anclas. Entran en cascada desde el arranque
    # del bloque, con un paso fijo. El bloque SÍ está anclado a la línea.
    for b in bloques:
        if b["tecnica"] not in TECNICAS_PIP:
            continue
        b["pip"] = zona_pip(geo, b.get("video_en", "derecha"))
        items = b.get("items", [])
        n = len(items) or 1
        paso = b.get("paso", PASO_PIP)
        # Si el item nombra SU palabra, entra cuando se la dice: es siempre
        # mejor que una cascada de tiempo fijo. La cascada queda para los casos
        # donde no hay palabra a la cual engancharse (cinco logos de marcas que
        # la frase no enumera). O todos los items la declaran o ninguno: media
        # cascada y media ancla se ve como un error de sincronía.
        con_ancla = [it for it in items if it.get("en")]
        if con_ancla and len(con_ancla) != len(items):
            die(f"El bloque '{b['id']}' declara 'en' en {len(con_ancla)} de "
                f"{len(items)} items. O todos o ninguno.")
        if con_ancla:
            b["anclas"] = [anclar(palabras, b["palabra_ini"], b["palabra_fin"],
                                  it["en"]) for it in items]
            fuera = [a for a in b["anclas"]
                     if not (b["start"] - 0.02 <= a <= b["end"] + 0.02)]
            if fuera:
                die(f"El bloque '{b['id']}' ancla items fuera de su ventana "
                    f"({b['start']:.2f}-{b['end']:.2f}s): {fuera}")
            if b["anclas"] != sorted(b["anclas"]):
                die(f"El bloque '{b['id']}' tiene sus palabras ancla desordenadas "
                    f"({b['anclas']}): entrarían al revés de como se dicen.")
        else:
            b["anclas"] = [round(b["start"] + ENTRADA_PIP + k * paso, 3)
                           for k in range(n)]
        ultima = b["anclas"][-1] + 0.30
        if ultima > b["end"] + 0.02:
            die(f"El bloque '{b['id']}' necesita {ultima - b['start']:.2f}s para "
                f"entrar entero y su ventana dura {b['end'] - b['start']:.2f}s. "
                f"Baja 'paso' o amplía su rango de palabras.")

    # ── Anclas de los gráficos: cada uno entra cuando se dice su palabra ──
    for b in bloques:
        if b["tecnica"] != "escena":
            continue
        items = b["filas"] if b.get("modo") == "panel" else b["items"]
        b["anclas"] = [anclar(palabras, b["palabra_ini"], b["palabra_fin"], it["en"])
                       for it in items]
        fuera = [a for a in b["anclas"] if not (b["start"] - 0.02 <= a <= b["end"] + 0.02)]
        if fuera:
            die(f"El bloque '{b['id']}' ancla gráficos fuera de su ventana "
                f"({b['start']:.2f}-{b['end']:.2f}s): {fuera}")
        # El bot entra con el bloque y pega el salto cuando se dice su palabra.
        # El salto tampoco se escribe a mano: sale de la transcripción.
        if b.get("bot"):
            b["bot_salta"] = anclar(palabras, b["palabra_ini"], b["palabra_fin"],
                                    b["bot"]["salta"])
            if not (b["start"] - 0.02 <= b["bot_salta"] <= b["end"] + 0.02):
                die(f"El bloque '{b['id']}' ancla el salto del bot fuera de su ventana "
                    f"({b['start']:.2f}-{b['end']:.2f}s): {b['bot_salta']}")

    # ── Efectos, sincronizados al frame del cambio visual ──
    efectos = []
    for b in bloques:
        t = b["tecnica"]
        if t in ("placa", "cierre"):
            efectos.append(("whoosh", b["start"]))
        if t == "escena":
            efectos.append(("whoosh", round(b["start"] - ENTRADA_ESCENA, 3)))
            sonido = "tecleo" if b.get("modo") == "panel" else "pop"
            for a in b["anclas"]:
                efectos.append((sonido, a))
        if t in TECNICAS_PIP:
            # El whoosh acompaña el movimiento del video, no la entrada del
            # gráfico: si suena cuando el gráfico ya está, se oye desfasado.
            efectos.append(("whoosh", round(b["start"] - ENTRADA_PIP, 3)))
            sonido = "chime" if t == "comparacion" else "pop"
            for a in b["anclas"]:
                efectos.append((sonido, a))
        if t == "tipografia":
            efectos.append(("impacto", b["start"]))
        if t == "terminal":
            efectos.append(("tecleo", b["start"] + 0.10))
        if t == "leads":
            paso = max(0.22, min(0.5, (b["end"] - b["start"]) / (len(b["filas"]) + 1)))
            for k in range(len(b["filas"])):
                efectos.append(("pop", b["start"] + 0.18 + k * paso))
        if t == "cierre":
            efectos.append(("chime", b["start"] + 0.22))
        if t == "medidor":
            efectos.append(("impacto", b["start"]))
        if t == "flecha":
            efectos.append(("pop", b["start"] + 0.12))

    if args.sin_efectos:
        efectos = []

    # ── Pistas ──
    p_vis = Pistas(1)
    for b in bloques:
        b["track"] = p_vis.asignar(b["start"], b["end"])
    # El bot vive lo mismo que su bloque pero es un clip aparte (está fuera de
    # la franja de gráficos), así que pide su propia pista al mismo pool.
    for b in bloques:
        if b.get("bot"):
            b["bot_track"] = p_vis.asignar(b["start"], b["end"])
    p_sub = Pistas(p_vis.desde + max(1, p_vis.usadas()))
    for s in subs:
        s["track"] = p_sub.asignar(s["start"], s["end"])
    p_sfx = Pistas(60)
    sfx, voz_db, factor_sfx = escalar_sfx(VIDEO)
    # `musica: {"archivo": null}` es como se declara "esta pieza no lleva
    # cama" sin borrar la nota que explica por que. Antes solo se miraba si
    # la clave existia, asi que ese null entraba igual a preparar la cama y
    # reventaba al construir la ruta del archivo.
    hay_cama = bool(musica_cfg and musica_cfg.get("archivo"))
    musica = None if (args.sin_musica or not hay_cama) \
        else preparar_cama(musica_cfg, VIDEO, dur_video)
    for i, (nombre, t) in enumerate(efectos):
        dur = sfx[nombre][1]
        efectos[i] = (nombre, round(t, 3), p_sfx.asignar(t, t + dur))
    # Segunda pasada: el pico ya esta igualado, pero un efecto sostenido con el
    # pico igualado igual tapa la voz. Se mide efecto contra voz EN SU VENTANA.
    vol_efecto, ajustes_sfx = (nivelar_efectos(VIDEO, efectos, sfx) if efectos
                               else ({}, []))

    # ══════════════ HTML ══════════════
    H: list[str] = []
    A = H.append

    A(f'<!doctype html>\n<html lang="es">\n<head>\n<meta charset="UTF-8" />')
    A(f'<meta name="viewport" content="width={geo["w"]}, height={geo["h"]}" />')
    A('<script src="assets/gsap.min.js"></script>')
    A(f"<style>{css(est, geo)}</style>\n</head>\n<body>")
    A(f'<div id="root" data-composition-id="main" data-start="0" '
      f'data-duration="{dur_video}" data-width="{geo["w"]}" data-height="{geo["h"]}" '
      f'data-fps="30">')

    # El fondo del PIP va ANTES del video, no después: los dos viven en la capa
    # 0 (la del video), así que el que se escribe último gana y tapaba el a-roll
    # entero. Emitido antes, el video se pinta encima y el fondo solo aparece
    # donde el video dejó de estar al achicarse: que es exactamente su trabajo.
    if any(b["tecnica"] in TECNICAS_PIP for b in bloques):
        A('  <div class="pip-fondo" style="opacity:0"></div>')

    A(f'  <video id="a-roll" src="reel_cortado.mp4" muted playsinline '
      f'data-start="0" data-duration="{dur_video}" data-track-index="0"></video>')
    A(f'  <audio id="a-roll-audio" src="reel_cortado.mp4" data-start="0" '
      f'data-duration="{dur_video}" data-track-index="59" data-volume="1"></audio>')

    if musica:
        A(f'  <audio id="musica" src="{musica["archivo"]}" data-start="0" '
          f'data-duration="{dur_video}" data-track-index="{MUSICA_TRACK}" '
          f'data-volume="{musica["volumen"]}"></audio>')

    tweens: list[str] = []

    # ── El video se achica en los bloques escena y vuelve al terminar ──
    # Se calcula aquí, no a ojo: dy es lo que hay que subir el video escalado
    # para que su borde de arriba caiga en esc_top.
    escenas = [b for b in bloques if b["tecnica"] == "escena"]
    if escenas:
        s = geo["esc_escala"]
        dy = round(geo["esc_top"] - (geo["h"] - geo["h"] * s) / 2.0, 1)
        radio = round(30 / s)
        # El subtítulo viaja CON el video, en el mismo tween. Si se queda en su
        # posición de pantalla completa, en escena cae encima de los gráficos.
        dy_sub = geo["esc_sub_top"] - geo["sub_top"]
        ventanas_esc = []
        for b in escenas:
            ini = round(b["start"] - ENTRADA_ESCENA, 3)
            fin = round(b["end"], 3)
            if ini < 0:
                die(f"El bloque escena '{b['id']}' arranca en {b['start']:.2f}s: no hay "
                    f"lugar para los {ENTRADA_ESCENA}s de entrada. Corre su rango de palabras.")
            ventanas_esc.append((ini, round(fin + SALIDA_ESCENA, 3), b["id"]))
            tweens += [
                f'tl.to("#a-roll", {{scale:{s}, y:{dy}, borderRadius:"{radio}px", '
                f'duration:{ENTRADA_ESCENA}, ease:"power3.inOut"}}, {ini});',
                f'tl.to("#a-roll", {{scale:1, y:0, borderRadius:"0px", '
                f'duration:{SALIDA_ESCENA}, ease:"power3.inOut"}}, {fin});',
            ]
            # El subtitulo viaja CON el video: si se queda en su posicion de
            # pantalla completa, en escena cae encima de los graficos. Sin
            # subtitulos no hay a quien mover, y emitir el tween igual deja a
            # GSAP avisando "target .sub not found" en cada corrida.
            if subs:
                tweens += [
                    f'tl.to(".sub", {{y:{dy_sub}, duration:{ENTRADA_ESCENA}, '
                    f'ease:"power3.inOut"}}, {ini});',
                    f'tl.to(".sub", {{y:0, duration:{SALIDA_ESCENA}, '
                    f'ease:"power3.inOut"}}, {fin});',
                ]
        # Si la vuelta a pantalla completa de una escena pisa el achique de la
        # siguiente, GSAP encadena dos tweens sobre la misma propiedad y el
        # video pega un salto. Se frena aquí en vez de renderizarlo así.
        for (a_ini, a_fin, a_id), (b_ini, _, b_id) in zip(ventanas_esc, ventanas_esc[1:]):
            if b_ini < a_fin:
                die(f"Las escenas '{a_id}' y '{b_id}' se pisan en el movimiento del video "
                    f"(la primera termina de volver en {a_fin:.2f}s y la segunda arranca "
                    f"en {b_ini:.2f}s). Separa sus rangos de palabras.")

    # ── Movimiento del video en los bloques PIP ──
    # Mismo criterio que escena: el corrimiento sale de la geometría y el
    # control frena si dos movimientos se pisan, porque serían dos tweens
    # encadenados sobre la misma propiedad y el video pega un salto.
    # Dos gráficos seguidos NO devuelven el video a pantalla completa en el
    # medio: encadenan de una posición a la otra. Volver y salir otra vez en
    # 0.1s es un rebote que se ve como un error, y además son dos tweens sobre
    # la misma propiedad pisándose. Cuando el siguiente bloque llega antes de
    # que termine la vuelta, esa vuelta no se emite: el movimiento siguiente la
    # reemplaza y el video viaja derecho de un lado al otro.
    pips = [b for b in bloques if b["tecnica"] in TECNICAS_PIP]
    tramos_pip, encadenados = [], 0
    for i, b in enumerate(pips):
        p = b["pip"]
        ini = round(b["start"] - ENTRADA_PIP, 3)
        fin = round(b["end"], 3)
        if ini < 0:
            die(f"El bloque '{b['id']}' arranca en {b['start']:.2f}s: no hay lugar "
                f"para los {ENTRADA_PIP}s de entrada del video.")
        radio = round(geo["pip_radio"] / p["escala"])
        tweens.append(
            f'tl.to("#a-roll", {{scale:{p["escala"]}, x:{p["dx"]}, y:{p["dy"]}, '
            f'borderRadius:"{radio}px", duration:{ENTRADA_PIP}, '
            f'ease:"power3.inOut"}}, {ini});')

        sig = pips[i + 1] if i + 1 < len(pips) else None
        sig_ini = round(sig["start"] - ENTRADA_PIP, 3) if sig else None
        encadena = sig is not None and sig_ini < fin + SALIDA_PIP
        if encadena:
            # Lo único intolerable es que el movimiento siguiente arranque antes
            # de que este haya terminado de entrar: ahí sí se pisan dos tweens.
            if sig_ini < ini + ENTRADA_PIP:
                die(f"Los bloques '{b['id']}' y '{sig['id']}' arrancan a "
                    f"{sig_ini - ini:.2f}s uno del otro y la entrada del video dura "
                    f"{ENTRADA_PIP}s. Separa sus rangos de palabras.")
            encadenados += 1
            tramos_pip.append((ini, sig_ini))
        else:
            tweens.append(
                f'tl.to("#a-roll", {{scale:1, x:0, y:0, borderRadius:"0px", '
                f'duration:{SALIDA_PIP}, ease:"power3.inOut"}}, {fin});')
            tramos_pip.append((ini, round(fin + SALIDA_PIP, 3)))

    # El fondo vive mientras el video está achicado, y se apaga solo cuando
    # vuelve a pantalla completa: si vive todo el video, lo tapa.
    fusionados: list[list[float]] = []
    for a, b_ in tramos_pip:
        if fusionados and a <= fusionados[-1][1] + 0.01:
            fusionados[-1][1] = max(fusionados[-1][1], b_)
        else:
            fusionados.append([a, b_])
    for a, b_ in fusionados:
        tweens += [f'tl.to(".pip-fondo", {{opacity:1, duration:0.20}}, {a});',
                   f'tl.to(".pip-fondo", {{opacity:0, duration:0.20}}, {round(b_ - 0.20, 3)});']

    # ── Control: el video no puede recibir dos movimientos a la vez ──
    # Los controles de arriba miran cada familia por separado: escena contra
    # escena, PIP contra PIP. Pero `escena` y `pip` mueven LA MISMA propiedad
    # de #a-roll, así que una escena que todavía está volviendo a pantalla
    # completa cuando arranca el achique de un PIP son dos tweens encadenados y
    # el video pega un salto. Se mide sobre los intervalos de movimiento reales.
    movimientos = []
    for b in bloques:
        if b["tecnica"] == "escena":
            movimientos.append((round(b["start"] - ENTRADA_ESCENA, 3),
                                round(b["end"] + SALIDA_ESCENA, 3), b["id"], "escena"))
        elif b["tecnica"] in TECNICAS_PIP:
            movimientos.append((round(b["start"] - ENTRADA_PIP, 3),
                                round(b["end"] + SALIDA_PIP, 3), b["id"], "pip"))
    movimientos.sort()
    for (a_i, a_f, a_id, a_t), (b_i, b_f, b_id, b_t) in zip(movimientos, movimientos[1:]):
        if b_i < a_f - 1e-6 and a_t != b_t:
            die(f"El movimiento del video de '{a_id}' ({a_t}: termina de volver en "
                f"{a_f:.2f}s) se pisa con el de '{b_id}' ({b_t}: arranca en "
                f"{b_i:.2f}s). Son dos tweens sobre la misma propiedad y el video "
                f"salta. Corre el rango de palabras de uno de los dos.")

    # ── Visuales ──
    for b in bloques:
        bid, dur = b["id"], round(b["end"] - b["start"], 3)
        attrs = (f'data-start="{b["start"]}" data-duration="{dur}" '
                 f'data-track-index="{b["track"]}"')
        t = b["tecnica"]

        if t in TECNICAS_PIP:
            lx, ly, lw, lh = b["pip"]["libre"]
            al_ras = " izq" if t == "titular" else ""
            A(f'  <div id="v-{bid}" class="clip gz{al_ras}" {attrs} '
              f'style="left:{lx}px; top:{ly}px; width:{lw}px; height:{lh}px">')
            if b.get("titulo"):
                A(f'    <div class="gz-tit" id="{bid}-tit">{esc(b["titulo"])}</div>')

            if t == "logos":
                items = b["items"]
                # Se parte en dos filas para que cinco fichas no queden en una
                # tira larguisima: con `libre` de 800 px, cinco de 172 no entran.
                corte = b.get("por_fila", 3)
                for r in range(0, len(items), corte):
                    A('    <div class="logo-fila">')
                    for k, it in enumerate(items[r:r + corte], start=r):
                        A(f'      <div class="logo-ficha" id="{bid}-i{k}">'
                          f'<div class="logo-caja">{svg_logo(it["logo"])}</div>'
                          f'<div class="logo-nom">{esc(it["nombre"])}</div></div>')
                        tweens.append(
                            f'tl.from("#{bid}-i{k}", {{opacity:0, y:26, scale:0.86, '
                            f'duration:0.34, ease:"back.out(1.6)"}}, {b["anclas"][k]});')
                    A('    </div>')

            elif t == "comparacion":
                if b.get("pregunta"):
                    A(f'    <div class="comp-preg" id="{bid}-preg">'
                      f'{esc(b["pregunta"])}</div>')
                    tweens.append(
                        f'tl.from("#{bid}-preg", {{opacity:0, y:18, duration:0.36, '
                        f'ease:"power3.out"}}, {round(b["start"] + 0.10, 3)});')
                A('    <div class="comp-fila">')
                for k, it in enumerate(b["items"]):
                    apaga = " apaga" if it.get("animo") == "frustrado" else ""
                    A(f'      <div class="comp-tarj{apaga}" id="{bid}-i{k}">')
                    A(f'        {svg_cara(it.get("animo", "contento"))}')
                    A(f'        <div class="comp-txt">')
                    A(f'          <div class="comp-et">{esc(it["etiqueta"])}</div>')
                    A(f'          <div class="comp-dato">{esc(it["dato"])}</div>')
                    A(f'          <div class="comp-barra"><i id="{bid}-b{k}"></i></div>')
                    A(f'        </div>')
                    A(f'      </div>')
                    tweens += [
                        f'tl.from("#{bid}-i{k}", {{opacity:0, y:30, duration:0.38, '
                        f'ease:"power3.out"}}, {b["anclas"][k]});',
                        # La barra crece: el dato se lee en el movimiento, no
                        # solo en el numero.
                        f'tl.to("#{bid}-b{k}", {{width:"{int(it.get("nivel", 50))}%", '
                        f'duration:0.55, ease:"power2.out"}}, '
                        f'{round(b["anclas"][k] + 0.18, 3)});',
                    ]
                A('    </div>')

            elif t == "ecosistema":
                A('    <div class="eco-caja" id="%s-caja">' % bid)
                A(f'      <div class="eco-et">{esc(b.get("etiqueta", "EL SISTEMA"))}</div>')
                A('      <div class="eco-grilla">')
                for k, it in enumerate(b["items"]):
                    A(f'        <div class="eco-item" id="{bid}-i{k}">'
                      f'{svg_logo(it["logo"])}</div>')
                    tweens.append(
                        f'tl.from("#{bid}-i{k}", {{opacity:0, scale:0.8, '
                        f'duration:0.32, ease:"back.out(1.7)"}}, {b["anclas"][k]});')
                A('      </div>')
                if b.get("pie"):
                    A(f'      <div class="eco-pie">{esc(b["pie"])}</div>')
                A('    </div>')
                tweens.append(
                    f'tl.from("#{bid}-caja", {{opacity:0, scale:0.94, duration:0.40, '
                    f'ease:"power3.out"}}, {round(b["start"] + 0.06, 3)});')

            elif t == "modelos":
                A('    <div class="mod-fila">')
                for k, it in enumerate(b["items"]):
                    A(f'      <div class="mod-tarj" id="{bid}-i{k}">'
                      f'<div class="mod-tab"></div>{svg_logo(it["logo"])}'
                      f'<div class="mod-nom">{esc(it["nombre"])}</div></div>')
                    tweens.append(
                        f'tl.from("#{bid}-i{k}", {{opacity:0, y:30, scale:0.88, '
                        f'duration:0.34, ease:"back.out(1.7)"}}, {b["anclas"][k]});')
                A('    </div>')

            elif t == "puntos":
                A('    <div class="pt-lista">')
                for k, it in enumerate(b["items"]):
                    A(f'      <div class="pt-fila" id="{bid}-i{k}">'
                      f'<span class="pt-n">{k + 1}</span>'
                      f'<span class="pt-txt">{esc(it["texto"])}</span></div>')
                    tweens.append(
                        f'tl.from("#{bid}-i{k}", {{opacity:0, x:-28, duration:0.34, '
                        f'ease:"power3.out"}}, {b["anclas"][k]});')
                A('    </div>')

            elif t == "titular":
                A(f'    <div class="tit-txt" id="{bid}-t">{esc(b["texto"])}</div>')
                tweens.append(
                    f'tl.from("#{bid}-t", {{opacity:0, y:24, duration:0.40, '
                    f'ease:"power3.out"}}, {round(b["start"] + 0.08, 3)});')
                if b.get("bajada"):
                    A(f'    <div class="tit-sub" id="{bid}-s">{esc(b["bajada"])}</div>')
                    tweens.append(
                        f'tl.from("#{bid}-s", {{opacity:0, y:16, duration:0.36, '
                        f'ease:"power3.out"}}, {round(b["start"] + 0.24, 3)});')
            A('  </div>')

        elif t in ("placa", "cierre"):
            A(f'  <div id="v-{bid}" class="clip placa" {attrs}>')
            A(f'    <div class="placa-fondo"></div>')
            A(f'    <div class="placa-textura"></div>')
            A(f'    <div class="placa-brillo"></div>')
            if t == "placa":
                A(f'    <div class="placa-linea" id="v-{bid}-linea"></div>')
                A(f'    <div class="placa-num" id="v-{bid}-num">{esc(b["numero"])}</div>')
                A(f'    <div class="placa-nom" id="v-{bid}-nom">{esc(b["nombre"])}</div>')
                A(f'    <div class="placa-marca" id="v-{bid}-marca">{esc(b["marca"])}</div>')
                tweens += [
                    f'tl.from("#v-{bid}-linea", {{scaleX:0, duration:0.32, ease:"power3.out"}}, {b["start"]});',
                    f'tl.from("#v-{bid}-num", {{opacity:0, y:56, duration:0.42, ease:"power3.out"}}, {b["start"] + 0.04});',
                    f'tl.from("#v-{bid}-nom", {{opacity:0, y:34, duration:0.40, ease:"power3.out"}}, {b["start"] + 0.16});',
                    f'tl.from("#v-{bid}-marca", {{opacity:0, duration:0.36, ease:"power2.out"}}, {b["start"] + 0.28});',
                ]
            else:
                A(f'    <div class="placa-marca" id="v-{bid}-t" style="top:{geo["placa_num_top"] - 70}px">{esc(b["titulo"])}</div>')
                A(f'    <div class="placa-num" id="v-{bid}-p" style="font-size:{int(geo["placa_num_px"] * 0.72)}px">{esc(b["palabra"])}</div>')
                A(f'    <div class="placa-nom" id="v-{bid}-r">{esc(b["remate"])}</div>')
                tweens += [
                    f'tl.from("#v-{bid}-t", {{opacity:0, duration:0.30, ease:"power2.out"}}, {b["start"]});',
                    f'tl.from("#v-{bid}-p", {{opacity:0, scale:0.72, duration:0.46, ease:"back.out(1.6)"}}, {b["start"] + 0.10});',
                    f'tl.from("#v-{bid}-r", {{opacity:0, y:28, duration:0.40, ease:"power3.out"}}, {b["start"] + 0.30});',
                ]
            A('  </div>')

        elif t == "medidor":
            # La barra se vacia en el tiempo del bloque menos la entrada y la
            # salida: si arranca en el frame 0 del clip, se pierde el impacto
            # del numero completo, y si llega a cero justo al cortar, no se ve
            # el cero. Los dos margenes son constantes, no numeros sueltos.
            t0 = round(b["start"] + ENTRADA_MEDIDOR, 3)
            t1 = round(b["end"] - SALIDA_MEDIDOR, 3)
            if t1 - t0 < MIN_VACIADO:
                die(f"El bloque '{bid}' deja {t1 - t0:.2f}s para vaciar la barra y "
                    f"hacen falta {MIN_VACIADO}s. Amplía su rango de palabras.")
            pasos = int(b.get("pasos", 25))
            desde, hasta = int(b.get("desde", 100)), int(b.get("hasta", 0))
            A(f'  <div id="v-{bid}" class="clip medidor" {attrs}>')
            A('    <div class="placa-fondo"></div>')
            A('    <div class="placa-textura"></div>')
            A('    <div class="placa-brillo"></div>')
            A('    <div class="med-caja">')
            A(f'      <div class="med-et" id="v-{bid}-et">{esc(b["etiqueta"])}</div>')
            A('      <div class="med-cifra">')
            for k in range(pasos + 1):
                val = round(desde + (hasta - desde) * k / pasos)
                A(f'        <span class="med-num" id="v-{bid}-n{k}">{val}'
                  f'<em>{esc(b.get("unidad", "%"))}</em></span>')
                tk = round(t0 + (t1 - t0) * k / pasos, 3)
                tweens.append(f'tl.set("#v-{bid}-n{k}", {{opacity:1}}, {tk});')
                if k < pasos:
                    tsig = round(t0 + (t1 - t0) * (k + 1) / pasos, 3)
                    tweens.append(f'tl.set("#v-{bid}-n{k}", {{opacity:0}}, {tsig});')
            A('      </div>')
            A(f'      <div class="med-pista"><i id="v-{bid}-fill"></i></div>')
            if b.get("pie"):
                A(f'      <div class="med-pie" id="v-{bid}-pie">{esc(b["pie"])}</div>')
            A('    </div>')
            A('  </div>')
            tweens += [
                f'tl.from("#v-{bid}-et", {{opacity:0, y:-16, duration:0.32, '
                f'ease:"power3.out"}}, {b["start"]});',
                # `ease:"none"` a proposito: la barra tiene que bajar al mismo
                # ritmo que la cifra, y la cifra son pasos parejos.
                f'tl.to("#v-{bid}-fill", {{width:"0%", duration:{round(t1 - t0, 3)}, '
                f'ease:"none"}}, {t0});',
            ]
            if b.get("pie"):
                t_pie = round(max(t0, min(t1 - 0.30, b["end"] - MIN_PIE_VISIBLE)), 3)
                tweens.append(
                    f'tl.from("#v-{bid}-pie", {{opacity:0, y:20, duration:0.36, '
                    f'ease:"power3.out"}}, {t_pie});')

        elif t == "flecha":
            A(f'  <div id="v-{bid}" class="clip flecha" {attrs}>')
            A(f'    <div class="fl-pill" id="v-{bid}-pill">{svg_flecha()}'
              f'<span class="fl-txt">{esc(b["texto"])}</span></div>')
            A('  </div>')
            # La flecha late en vez de quedarse quieta: es lo unico que se
            # mueve en un plano en el que la cara no se toca.
            libre = max(0.0, dur - 0.5)
            repeticiones = max(1, int(libre / FLECHA_CICLO))
            tweens += [
                f'tl.from("#v-{bid}-pill", {{opacity:0, y:26, duration:0.38, '
                f'ease:"back.out(1.5)"}}, {b["start"]});',
                f'tl.to("#v-{bid}-pill .fl-glifo", {{y:9, duration:{FLECHA_CICLO}, '
                f'ease:"sine.inOut", yoyo:true, repeat:{repeticiones}}}, '
                f'{round(b["start"] + 0.38, 3)});',
                f'tl.to("#v-{bid}-pill", {{opacity:0, duration:0.30, '
                f'ease:"power2.in"}}, {round(b["end"] - 0.30, 3)});',
            ]

        elif t == "tipografia":
            A(f'  <div id="v-{bid}" class="clip hook" {attrs}>')
            A(f'    <span class="hook-l1" id="v-{bid}-1">{esc(b["titulo"])}</span>')
            A(f'    <span class="hook-l2" id="v-{bid}-2">{esc(b["subtitulo"])}</span>')
            A(f'    <span class="hook-l3" id="v-{bid}-3">{esc(b["remate"])}</span>')
            A('  </div>')
            tweens += [
                f'tl.from("#v-{bid}-1", {{opacity:0, y:44, duration:0.40, ease:"power3.out"}}, {b["start"]});',
                f'tl.from("#v-{bid}-2", {{opacity:0, y:44, duration:0.40, ease:"power3.out"}}, {b["start"] + 0.12});',
                f'tl.from("#v-{bid}-3", {{opacity:0, duration:0.38, ease:"power2.out"}}, {b["start"] + 0.30});',
            ]

        elif t == "escena":
            # El video se achica y se ancla arriba; los gráficos entran abajo,
            # cada uno cuando se dice su palabra. El achique se hace aquí y no
            # con una capa encima porque en este encuadre el sujeto llega al
            # borde inferior: superponer taparía el torso, no el fondo.
            modo = b.get("modo", "chips")
            A(f'  <div id="v-{bid}" class="clip escena" {attrs}>')

            if modo == "panel":
                filas = b["filas"]
                alto_fila = max(38, min(geo["fila_alto"],
                                        int((geo["graf_alto"] - 52 - 24 - 4
                                             - 10 * max(0, len(filas) - 1)) / max(1, len(filas)))))
                A(f'    <div class="escena-panel term" id="v-{bid}-caja">')
                A(f'      <div class="mock-barra"><span class="mock-punto"></span>'
                  f'<span class="mock-punto"></span><span class="mock-punto"></span>'
                  f'<span class="mock-titulo">{esc(b["titulo"])}</span></div>')
                A('      <div class="mock-cuerpo">')
                tweens.append(
                    f'tl.from("#v-{bid}-caja", {{opacity:0, y:34, duration:0.40, '
                    f'ease:"power3.out"}}, {b["start"]});')
                for k, f in enumerate(filas):
                    fid = f"v-{bid}-f{k}"
                    px = min(geo["fila_px"], int(alto_fila * 0.44))
                    A(f'        <div class="fila" id="{fid}" style="height:{alto_fila}px; '
                      f'flex:0 0 {alto_fila}px; font-size:{px}px">'
                      f'<span class="fila-punta">$</span><span>{esc(f["texto"])}</span></div>')
                    tweens.append(
                        f'tl.from("#{fid}", {{opacity:0, x:-24, duration:0.28, '
                        f'ease:"power3.out"}}, {b["anclas"][k]});')
                A('      </div>\n    </div>')
            else:
                for k, it in enumerate(b["items"]):
                    cid = f"v-{bid}-c{k}"
                    A(f'    <div class="chip" id="{cid}">')
                    A('      <div class="chip-marca"></div>')
                    if it.get("icono"):
                        A(f'      <div class="chip-icono">{esc(it["icono"])}</div>')
                    A(f'      <div class="chip-txt">{esc(it["texto"])}</div>')
                    if it.get("pie"):
                        A(f'      <div class="chip-sub">{esc(it["pie"])}</div>')
                    A('    </div>')
                    tweens.append(
                        f'tl.from("#{cid}", {{opacity:0, y:38, scale:0.88, duration:0.36, '
                        f'ease:"back.out(1.7)"}}, {b["anclas"][k]});')
            A('  </div>')

            # El bot es un clip aparte de la franja: entra con el bloque desde
            # fuera del frame, flota mientras dura y pega un salto justo cuando
            # se dice su palabra.
            if b.get("bot"):
                bot = f"v-{bid}-bot"
                A(f'  <div id="{bot}" class="clip bot" data-start="{b["start"]}" '
                  f'data-duration="{dur}" data-track-index="{b["bot_track"]}">')
                A('    <div class="bot-luz"></div>')
                A('    <img class="bot-img" src="assets/img/claude-bot-recorte.png" '
                  'alt="" />')
                A('  </div>')
                # Cuántos latidos entran en lo que queda del bloque: el ciclo es
                # fijo y la cantidad sale de la duración, no de un número puesto.
                libre = max(0.0, b["end"] - (b["start"] + BOT_ENTRADA))
                repeticiones = max(1, int(libre / BOT_CICLO))
                salto = b["bot_salta"]
                tweens += [
                    f'tl.from("#{bot}", {{opacity:0, x:210, y:-30, rotation:16, '
                    f'scale:0.7, duration:{BOT_ENTRADA}, ease:"back.out(1.5)"}}, '
                    f'{b["start"]});',
                    f'tl.to("#{bot} .bot-img", {{y:-15, rotation:-2.5, '
                    f'duration:{BOT_CICLO}, ease:"sine.inOut", yoyo:true, '
                    f'repeat:{repeticiones}}}, {round(b["start"] + BOT_ENTRADA, 3)});',
                    f'tl.to("#{bot}", {{scale:1.11, duration:0.14, '
                    f'ease:"power2.out"}}, {salto});',
                    f'tl.to("#{bot}", {{scale:1, duration:0.30, '
                    f'ease:"elastic.out(1,0.5)"}}, {round(salto + 0.14, 3)});',
                ]

        else:  # panel / terminal / chat / leads: mockups sobre el video atenuado
            # Alto del panel según su contenido, y en dos columnas si hace falta
            # para no crecer hacia abajo y tapar los ojos.
            n_filas = 2 if t == "chat" else len(b.get("filas", []))
            # Cuántas columnas es decisión de CONTENIDO, no de cantidad: los
            # comandos son cortos y entran de a dos; una fila de lead
            # (nombre + rol + estado) no entra en media columna.
            cols = 2 if b.get("columnas") == 2 and t != "chat" else 1
            doble = cols == 2
            n_alto = -(-n_filas // cols)
            # −4 px por el borde de 2 px de la caja: con box-sizing el borde
            # come altura interna y el contenido se pasaba justo por eso.
            libre = (geo["mock_alto"] - geo["mock_barra"] - 2 * geo["mock_pad"] - 4
                     - geo["mock_gap"] * max(0, n_alto - 1))
            alto_fila = max(40, min(geo["fila_alto"], int(libre / max(1, n_alto))))
            alto_caja = min(geo["mock_alto"],
                            geo["mock_barra"] + 2 * geo["mock_pad"] + 4
                            + n_alto * alto_fila + geo["mock_gap"] * max(0, n_alto - 1))

            A(f'  <div id="v-{bid}" class="clip mock" {attrs}>')
            A(f'    <div class="velo" id="v-{bid}-velo"></div>')
            clase = "mock-caja term" if t == "terminal" else "mock-caja"
            A(f'    <div class="{clase}" id="v-{bid}-caja" style="height:{alto_caja}px">')
            A(f'      <div class="mock-barra"><span class="mock-punto"></span>'
              f'<span class="mock-punto"></span><span class="mock-punto"></span>'
              f'<span class="mock-titulo">{esc(b["titulo"])}</span></div>')
            A(f'      <div class="mock-cuerpo{" doble" if doble else ""}">')
            tweens += [
                f'tl.from("#v-{bid}-velo", {{opacity:0, duration:0.26, ease:"power2.out"}}, {b["start"]});',
                f'tl.from("#v-{bid}-caja", {{opacity:0, y:40, scale:0.97, duration:0.42, ease:"power3.out"}}, {b["start"]});',
            ]
            if t == "chat":
                A(f'        <div class="burbuja pregunta" id="v-{bid}-q">{esc(b["pregunta"])}</div>')
                A(f'        <div class="burbuja respuesta" id="v-{bid}-a">{esc(b["respuesta"])}</div>')
                tweens += [
                    f'tl.from("#v-{bid}-q", {{opacity:0, x:-30, duration:0.34, ease:"power3.out"}}, {b["start"] + 0.24});',
                    f'tl.from("#v-{bid}-a", {{opacity:0, x:30, duration:0.34, ease:"power3.out"}}, {b["start"] + 0.62});',
                ]
            else:
                filas = b["filas"]
                # Las filas entran repartidas dentro de la ventana del bloque:
                # el visual acompaña lo que se dice mientras se dice.
                # Las filas terminan de entrar en la primera mitad del bloque,
                # así el panel se ve completo la mayor parte del tiempo.
                util = max(0.4, (b["end"] - b["start"]) * 0.35)
                paso = util / max(1, len(filas))
                px = min(geo["fila_px"], int(alto_fila * 0.42))
                estilo_fila = (f'style="height:{alto_fila}px; flex:0 0 {alto_fila}px; '
                               f'font-size:{px}px"')
                for k, f in enumerate(filas):
                    fid = f"v-{bid}-f{k}"
                    if t == "leads":
                        nom, rol, ok = f
                        A(f'        <div class="fila" id="{fid}" {estilo_fila}>'
                          f'<span class="fila-punta">●</span>'
                          f'<span>{esc(nom)}</span>'
                          f'<span class="fila-sec">{esc(rol)}</span>'
                          f'<span class="fila-ok">{esc(ok)}</span></div>')
                    elif t == "terminal":
                        A(f'        <div class="fila" id="{fid}" {estilo_fila}>'
                          f'<span class="fila-punta">$</span><span>{esc(f)}</span></div>')
                    else:
                        A(f'        <div class="fila" id="{fid}" {estilo_fila}>'
                          f'<span class="fila-punta">{k + 1}</span><span>{esc(f)}</span></div>')
                    tweens.append(
                        f'tl.from("#{fid}", {{opacity:0, x:-26, duration:0.30, '
                        f'ease:"power3.out"}}, {round(b["start"] + 0.22 + k * paso, 3)});')
            A('      </div>\n    </div>\n  </div>')

    # ── Subtítulos ──
    for i, s in enumerate(subs):
        txt = " ".join(palabras[k]["text"] for k in s["indices"])
        chico = " chico" if len(txt) > 22 else ""
        dur = round(s["end"] - s["start"], 3)
        A(f'  <div id="sub-{i}" class="clip sub" data-start="{s["start"]}" '
          f'data-duration="{dur}" data-track-index="{s["track"]}">')
        # Una sola caja de texto y sin `<span>` por palabra: el subtítulo va
        # blanco de punta a punta y no se resalta la palabra que se dice. Los
        # spans existían solo para pintarla, así que sin resalte quedaban como
        # nodos vacíos que el control de solapes reportaba uno contra otro.
        A(f'    <div class="sub-caja"><div class="sub-texto{chico}">'
          f'{esc(txt.upper())}</div></div>')
        A('  </div>')

    # ── Efectos ──
    for i, (nombre, t, track) in enumerate(efectos):
        arch, dur, _ = sfx[nombre]
        vol = vol_efecto.get(i, sfx[nombre][2])
        A(f'  <audio id="sfx-{i}-{nombre}" src="{arch}" data-start="{t}" '
          f'data-duration="{dur}" data-track-index="{track}" data-volume="{vol}"></audio>')

    A('</div>')
    A('<script>')
    A('window.__timelines = window.__timelines || {};')
    A('const tl = gsap.timeline({ paused: true });')
    for t in tweens:
        A(t)
    A('window.__timelines["main"] = tl;')
    A('</script>\n</body>\n</html>')

    SALIDA.write_text("\n".join(H), encoding="utf-8")

    # ── Control 5: el lienzo mide lo mismo que la geometría ──
    html = SALIDA.read_text(encoding="utf-8")
    if f'data-width="{geo["w"]}"' not in html or f'data-height="{geo["h"]}"' not in html:
        die("El lienzo declarado no coincide con la geometría maquetada.")

    reporte = {
        "formato": {"orientacion": orient, "lienzo": f"{geo['w']}x{geo['h']}",
                    "origen_geometria": geo["origen"],
                    "coincide_con_maqueta": True},
        "estilo": args.estilo,
        "duracion_s": dur_video,
        "palabras": len(palabras),
        "subtitulos": len(subs),
        "subtitulos_recortados": recortes,
        "visuales": [{"id": b["id"], "tecnica": b["tecnica"],
                      "pantalla_completa": bool(b.get("pantalla_completa")),
                      "start": b["start"], "end": b["end"], "track": b["track"]}
                     for b in bloques],
        "efectos": [{"nombre": n, "t": t, "track": tr,
                     "volumen": vol_efecto.get(i, sfx[n][2])}
                    for i, (n, t, tr) in enumerate(efectos)],
        "efectos_bajados": ajustes_sfx,
        "mezcla": {"pico_voz_db": voz_db, "margen_db": SFX_BAJO_LA_VOZ_DB,
                   "factor_sfx": round(factor_sfx, 4),
                   "volumenes": {k: v[2] for k, v in sfx.items()},
                   "musica": musica or ("omitida por --sin-musica" if hay_cama
                                        else "no aplica (visuales.json no declara cama)")},
        "pistas": {"visuales": p_vis.usadas(), "subtitulos": p_sub.usadas(),
                   "efectos": p_sfx.usadas()},
        "contraste": filas_contraste,
        "controles": {
            "alternancia_de_tecnica": "ok",
            "sin_dos_pantallas_completas_a_la_vez": "ok",
            "cobertura_de_palabras": (
                "no aplica (--sin-subtitulos: sin banda que cubrir, el control "
                "no puede fallar y aprobarlo en falso es peor que no correrlo)"
                if args.sin_subtitulos else
                f"ok: 0 huérfanas de {len(palabras)} (solo cuentan subtítulos "
                f"y visuales que tapan la banda; los mockups NO)"),
            "lienzo_igual_a_geometria": "ok",
            "movimiento_del_video_sin_solapes": (
                f"ok: {len(movimientos)} movimiento(s), ninguno encima de otro"
                if movimientos else "no aplica (ningún bloque mueve el video)"),
            "subtitulos_fuera_de_zona_intocable": (
                "no aplica (--sin-subtitulos)" if args.sin_subtitulos else "ok"),
            "subtitulos_sin_solaparse_entre_si": (
                "no aplica (--sin-subtitulos)" if args.sin_subtitulos else "ok"),
            "caja_del_bot_fuera_del_texto": "ok" if any(b.get("bot") for b in bloques)
                                            else "no aplica (ningún bloque usa bot)",
            "contraste_AA": "ok",
        },
        "mockups_invaden": invasion,
    }
    write_json(REPORTE, reporte)

    print(f"Formato   : {orient} → lienzo {geo['w']}x{geo['h']} ({geo['origen']})")
    print(f"Estilo    : {args.estilo}")
    print(f"Duración  : {dur_video}s · {len(palabras)} palabras")
    print(f"Subtítulos: {len(subs)} grupos ({recortes} recortados por cruce con un visual)")
    print(f"Visuales  : {len(bloques)} bloques, técnicas "
          f"{' → '.join(firma(b) for b in bloques)}")
    print(f"Efectos   : {len(efectos)} en {p_sfx.usadas()} pistas · voz pica en "
          f"{voz_db:.1f} dB, los efectos {SFX_BAJO_LA_VOZ_DB:.0f} dB por debajo")
    if ajustes_sfx:
        print(f"            {len(ajustes_sfx)} bajado(s) por sonoridad "
              f"(techo: {SFX_SOBRE_LA_VOZ_RMS_DB:.0f} dB sobre la voz en su ventana)")
        for a in ajustes_sfx:
            print(f"              {a['t']:6.2f}s {a['efecto']:8} estaba "
                  f"{a['exceso_db']:+.1f} dB de más → volumen {a['volumen']}")
    if musica:
        print(f"Música    : cama {Path(musica['fuente']).name} · voz {musica['voz_lufs']:.1f} LUFS, "
              f"cama a {musica['objetivo_lufs']:.1f} LUFS "
              f"({MUSICA_BAJO_LA_VOZ_LU:.0f} LU por debajo) · "
              f"ganancia {musica['ganancia_db']:.1f} dB → volumen {musica['volumen']}")
    else:
        print(f"Música    : sin cama"
              f"{' (--sin-musica: build de verificación)' if hay_cama else ''}")
    print(f"Contraste : mínimo {min(f['ratio'] for f in filas_contraste)}:1 (AA normal exige 4.5)")
    print(f"Controles : alternancia ok · sin solapes ok · movimiento del video ok · "
          f"lienzo ok · contraste ok · cobertura "
          f"{'NO APLICA (sin subtítulos)' if args.sin_subtitulos else 'ok'}")
    print(f"\n-> {SALIDA}")
    print(f"-> {REPORTE}")


if __name__ == "__main__":
    main()
