"""Verifica la IMAGEN del corte: transiciones del tablero y avance de los pasos.

Por que existe
--------------
Todos los verificadores del proyecto miran audio y texto, porque hasta ahora
todo el material era una cara hablando. Con una grabacion de pantalla aparecen
dos defectos que ninguno de ellos puede ver, porque el audio sale perfecto:

  1. **Corte adentro de una transicion del tablero.** El tablero cambia de zona
     con un movimiento/fundido de alrededor de un segundo. Un corte que cae ahi
     deja el movimiento a la mitad y salta.
  2. **El tablero avanza mal.** Si la toma buena se grabo DESPUES de haber
     apretado la flecha, el audio de un bloque suena sobre la zona siguiente. Lo
     que si se puede medir de eso es que el tablero retroceda o salte dos zonas.

Independencia (misma doctrina que `verify_cut.py`)
--------------------------------------------------
  - **No lee `plan_corte.json`.** No sabe donde se corto ni por que.
  - Su evidencia son los CUADROS del video final, no el plan del que corto.
  - El veredicto se calcula UNA sola vez; el JSON y la consola salen del mismo
    objeto. Si no aprueba, `sys.exit(1)`.

Como mide (y por que asi)
-------------------------
El tablero es 95% fondo plano oscuro y sus transiciones son **fundidos suaves**:
comparar un cuadro con el anterior no las ve (cada cuadro cambia poquisimo, por
debajo del ruido del encoder). Medido en el crudo de C2-01: en una ventana de
90 s que contiene una transicion completa, la diferencia cuadro-a-cuadro nunca
supera al ruido de compresion.

Por eso se miden dos cosas distintas:

  - `lento[i]`  : fraccion de pixeles del tablero que cambian entre el cuadro i
                  y el cuadro de **medio segundo antes**. Un tablero quieto da
                  ~0; cualquier transicion, rapida o en fundido, se dispara.
                  Con esto se ubican las TRANSICIONES.
  - `rapido[i]` : fraccion que cambia contra el cuadro **anterior**. Un fundido
                  no lo mueve mas alla del ruido; un SALTO (un empalme, o un
                  cambio instantaneo) si. El umbral (0.09) esta medido: en 90 s
                  de crudo SIN cortar, con once fundidos completos, el maximo
                  cuadro-a-cuadro es 0.060; en un corte metido a proposito en el
                  medio de un fundido, 0.115.

Y de ahi sale el control que importa: **un salto adentro de una transicion es un
corte que partio el movimiento al medio.** No hace falta saber donde se corto:
la propiedad se lee del video.

  - `paso`      : cual de los puntos indicadores (abajo a la derecha) esta
                  encendido en ambar. Las ranuras de los puntos se detectan
                  solas por la mediana temporal de la franja.

Controles
  C1 (rechaza)  ningun salto del tablero cuando el tablero YA se estaba
                moviendo (o sea: ningun corte adentro de una transicion en curso)
  C2 (rechaza)  el paso del tablero nunca retrocede
  C3 (rechaza)  el paso nunca avanza mas de uno por vez
  C4 (dato)     cambios de paso que ocurren de golpe, sin transicion: es lo
                normal en un corte duro entre bloques (la transicion vivia en el
                material descartado). Se listan para mirarlos, no rechazan.
  C5 (dato)     pasos del tablero que no aparecen en el corte, y cambios de
                layout de Loom (camara completa <-> pantalla con burbuja).

Que NO puede ver (leer esto antes de confiar en un APROBADO)
------------------------------------------------------------
  - **Si lo que se dice corresponde a la zona que se muestra.** Eso es sentido,
    no pixeles: el tablero puede avanzar perfecto y aun asi una frase caer sobre
    la zona equivocada. Se revisa a ojo con `contact_sheet.py --tiempos`.
  - Errores DENTRO de una zona (un dato mal escrito en el tablero).
  - Una transicion que en el crudo ya salia mal.
  - Los EMPALMES no se detectan de forma confiable: se buscan por el salto de
    pose de la burbuja de camara y, medido contra el plan de C2-01, ese detector
    encuentra alrededor de la mitad. Por eso los empalmes se reportan como dato
    y NINGUN control depende de ellos.
  - **Un corte que se lleva el fundido de SALIDA entero.** Si el material que
    entra empieza con el tablero ya vacio, el empalme va de un tablero lleno a un
    lienzo vacio y despues entra el fundido completo. C1 no lo ve por dos
    razones: el tablero es de bajisimo contraste (tarjetas verde oscuro sobre
    fondo mas oscuro), asi que ese cambio no llega al umbral de salto, y ademas
    ANTES del corte el tablero estaba quieto. Paso en C2-02 en el paso 4 -> 5
    (segundo 213.35) y se detecto mirando cuadros, no por codigo.

Uso:  python scripts/verify_visual.py --video output/C2/C2-01-limpio.mp4 [--pasos 8]
Sale: work/verificacion_visual.json   (exit 0 aprobado / 1 rechazado)
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np

from common import WORK, die, ffprobe, write_json

OUT = WORK / "verificacion_visual.json"

# --- Geometria, en fraccion del cuadro (Loom: burbuja abajo a la izquierda) ---
PIP = (0.010, 0.640, 0.170, 0.995)     # ventana de camara
FRANJA = (0.840, 0.900, 1.000, 0.975)  # franja donde viven los puntos del tablero

# --- Medicion ---
# 960x540: con 640x360 los puntos indicadores de un 4K quedan de 4 px y dos
# vecinos se fusionan en una sola ranura (medido: 7 ranuras donde hay 8).
ANCHO, ALTO = 960, 540   # a esto se baja cada cuadro para medir
UMBRAL_PIX = 10          # a partir de cuanto un pixel "cambio"
RETARDO_S = 0.50         # contra que tan atras se compara para ver transiciones
MIN_AMBER = 6            # pixeles ambar minimos para decir "hay punto encendido"
MAX_ANCHO_AMBER = 0.12   # el ambar tiene que ser un punto, no media pantalla

# --- Transiciones y saltos del tablero ---
UMBRAL_TRANSICION = 0.030   # fraccion del tablero que cambio en RETARDO_S
UMBRAL_SALTO = 0.090        # fraccion que cambia de un cuadro al siguiente
MIN_TRANSICION_S = 0.10     # runs mas cortos son ruido
BORDE_SALTO = 2             # cuadros de tolerancia para "pegado al borde"

# --- Empalmes (solo informativo) ---
VENTANA_MEDIANA = 31
FACTOR_EMPALME = 3.0
PISO_EMPALME = 0.30


def leer_senales(video: Path, fps: float, pip=PIP, franja=FRANJA,
                 w: int = ANCHO, h: int = ALTO) -> dict:
    """Una sola pasada de decodificacion. Devuelve las series por cuadro."""
    px0, py0 = int(pip[0] * w), int(pip[1] * h)
    px1, py1 = int(pip[2] * w), int(pip[3] * h)
    fx0, fy0 = int(franja[0] * w), int(franja[1] * h)
    fx1, fy1 = int(franja[2] * w), int(franja[3] * h)

    fuera_pip = np.ones((h, w), bool)
    fuera_pip[py0:py1, px0:px1] = False
    retardo = max(2, int(round(RETARDO_S * fps)))

    proc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-i", str(video),
         "-vf", f"scale={w}:{h}:flags=bilinear",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        stdout=subprocess.PIPE, bufsize=10 ** 8)

    n = w * h * 3
    burbuja, rapido, lento = [0.0], [0.0], [0.0]
    cols_ambar, cols_punto = [], []
    anillo: list[np.ndarray] = []
    previa = None
    while True:
        crudo = proc.stdout.read(n)
        if len(crudo) < n:
            break
        f = np.frombuffer(crudo, np.uint8).reshape(h, w, 3).astype(np.int16)
        gris = f.mean(axis=2).astype(np.float32)
        if previa is not None:
            d = np.abs(gris - previa)
            burbuja.append(float((d[py0:py1, px0:px1] > UMBRAL_PIX).mean()))
            rapido.append(float((d[fuera_pip] > UMBRAL_PIX).mean()))
            if len(anillo) >= retardo:
                dl = np.abs(gris - anillo[0])
                lento.append(float((dl[fuera_pip] > UMBRAL_PIX).mean()))
            else:
                lento.append(0.0)
        anillo.append(gris)
        if len(anillo) > retardo:
            anillo.pop(0)
        franja = f[fy0:fy1, fx0:fx1]
        R, G, B = franja[:, :, 0], franja[:, :, 1], franja[:, :, 2]
        ambar = (R > 110) & ((R - B) > 55) & ((R - G) > 20)
        gris_franja = franja.mean(axis=2)
        punto = (gris_franja > 45) & (gris_franja < 230)
        cols_ambar.append(ambar.sum(axis=0).astype(np.uint16))
        cols_punto.append(punto.sum(axis=0).astype(np.uint16))
        previa = gris
    proc.stdout.close()
    proc.wait()
    if not cols_ambar:
        die(f"No pude decodificar cuadros de {video}")
    return {
        "burbuja": np.array(burbuja, float),
        "rapido": np.array(rapido, float),
        "lento": np.array(lento, float),
        "ambar": np.stack(cols_ambar),
        "punto": np.stack(cols_punto),
        "retardo": retardo,
    }


def ranuras_de_puntos(punto: np.ndarray, ambar: np.ndarray) -> list[float]:
    """Posiciones (en columnas) de los puntos indicadores del tablero.

    MEDIANA sobre los cuadros, no suma: el video puede tener tramos sin tablero
    (Loom a camara completa) y ahi la franja muestra la habitacion. Sumando, esa
    habitacion inventa ranuras; con la mediana pesa lo que se ve casi siempre,
    que es el tablero.
    """
    perfil = (np.median(punto.astype(np.float64), axis=0)
              + np.median(ambar.astype(np.float64), axis=0))
    if perfil.max() <= 0:
        return []
    activo = perfil >= perfil.max() * 0.35
    ranuras, i = [], 0
    while i < len(activo):
        if activo[i]:
            j = i
            while j < len(activo) and activo[j]:
                j += 1
            peso = perfil[i:j]
            ranuras.append(float((np.arange(i, j) * peso).sum() / peso.sum()))
            i = j
        else:
            i += 1
    return ranuras


def paso_por_cuadro(ambar: np.ndarray, ranuras: list[float]) -> np.ndarray:
    """Indice de paso (1..N) por cuadro; 0 = no hay tablero visible."""
    total = ambar.sum(axis=1)
    idx = np.arange(ambar.shape[1])
    ancho_max = MAX_ANCHO_AMBER * ambar.shape[1]
    pasos = np.zeros(len(total), int)
    for i, tot in enumerate(total):
        if tot < MIN_AMBER or not ranuras:
            continue
        cols = np.nonzero(ambar[i])[0]
        if (cols.max() - cols.min()) > ancho_max:
            continue  # ambar disperso: no es un punto del tablero
        c = float((idx * ambar[i]).sum() / tot)
        pasos[i] = int(np.argmin([abs(c - r) for r in ranuras])) + 1
    suave = pasos.copy()
    for i in range(2, len(pasos) - 2):
        suave[i] = int(np.median(pasos[i - 2:i + 3]))
    return suave


def corridas(mascara: np.ndarray) -> list[tuple[int, int]]:
    """Tramos [i, j) donde la mascara es True."""
    out, i = [], 0
    while i < len(mascara):
        if mascara[i]:
            j = i
            while j < len(mascara) and mascara[j]:
                j += 1
            out.append((i, j))
            i = j
        else:
            i += 1
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--pasos", type=int, default=None,
                    help="cuantos pasos tiene el tablero de esta leccion (del "
                         "guion). Solo informa cuales no aparecen.")
    ap.add_argument("--salida", default=str(OUT))
    ap.add_argument("--dump", default=None,
                    help="guarda las series por cuadro (.npz) para calibrar")
    ap.add_argument("--pip", default=None,
                    help="caja de la burbuja de camara, en fraccion del cuadro: "
                         "x0,y0,x1,y1. Cambia con el layout de Loom (en C2-01 es "
                         "rectangular y chica, en C2-02 es un circulo mas grande).")
    ap.add_argument("--franja", default=None,
                    help="franja de los puntos indicadores: x0,y0,x1,y1")
    args = ap.parse_args()

    video = Path(args.video)
    if not video.exists():
        die(f"No existe {video}")

    def caja(txt, porde):
        if not txt:
            return porde
        partes = [float(x) for x in txt.split(",")]
        if len(partes) != 4:
            die(f"La caja tiene que ser x0,y0,x1,y1 y vino: {txt}")
        return tuple(partes)

    pip = caja(args.pip, PIP)
    franja = caja(args.franja, FRANJA)

    meta = ffprobe(video)
    v = next(s for s in meta["streams"] if s["codec_type"] == "video")
    num, _, den = (v.get("avg_frame_rate") or "30/1").partition("/")
    fps = float(num) / float(den or 1)
    dur = float(meta["format"]["duration"])
    print(f"Midiendo {video.name} - {v['width']}x{v['height']} @ {fps:.2f} fps, "
          f"{dur:.2f}s. Una pasada de cuadros ...")

    s = leer_senales(video, fps, pip, franja)
    burbuja, rapido, lento = s["burbuja"], s["rapido"], s["lento"]
    nf = len(rapido)

    def t(i: int) -> float:
        return round(i / fps, 3)

    ranuras = ranuras_de_puntos(s["punto"], s["ambar"])
    pasos = paso_por_cuadro(s["ambar"], ranuras)
    hay_tablero = pasos > 0

    if args.dump:
        np.savez_compressed(args.dump, burbuja=burbuja, rapido=rapido, lento=lento,
                            pasos=pasos, fps=fps)
        print(f"   series por cuadro -> {args.dump}")

    # Los controles de tablero SOLO valen donde hay tablero. En los tramos de
    # camara completa (Loom sin compartir pantalla) la "zona del tablero" es la
    # persona y la habitacion: ahi cualquier gesto mueve mas pixeles que un
    # fundido, y sin esta mascara el control marcaba siete falsos en los
    # primeros 34 s de C2-01, que son camara.
    retardo = s["retardo"]
    tab = hay_tablero.copy()
    lento_valido = np.array([bool(tab[i] and tab[max(0, i - retardo - 1)])
                             for i in range(nf)])
    rapido_valido = np.array([bool(tab[i] and tab[i - 1]) for i in range(nf)])
    rapido_valido[0] = False

    # --- Transiciones: el tablero cambio respecto de medio segundo antes ---
    corridas_lento = [(a, b) for a, b in corridas((lento >= UMBRAL_TRANSICION)
                                                  & lento_valido)
                      if (b - a) / fps >= MIN_TRANSICION_S]
    # --- Saltos: cambio instantaneo del tablero ---
    crudos = [i for i in range(1, nf) if rapido[i] >= UMBRAL_SALTO
              and rapido_valido[i]]
    saltos = []
    for i in crudos:
        if saltos and i - saltos[-1] <= 2:
            if rapido[i] > rapido[saltos[-1]]:
                saltos[-1] = i
            continue
        saltos.append(i)

    # Un cambio INSTANTANEO tambien enciende `lento` durante `retardo` cuadros.
    # Ese run no es una transicion: es la sombra del salto. Se separa por largo.
    sombra = retardo + int(0.10 * fps)
    reales, instantaneas = [], []
    for a, b in corridas_lento:
        (instantaneas if (b - a) <= sombra else reales).append((a, b))

    # --- C1: un salto que ocurre mientras el tablero se estaba moviendo ---
    #
    # No se compara contra la lista de transiciones "completas": un corte metido
    # en el medio de un fundido lo deja TRUNCADO, y truncado se parece a un
    # cambio instantaneo. Se pregunta al reves, sobre el cuadro: ¿el tablero ya
    # venia moviendose el cuadro ANTES del salto, o seguia moviendose despues de
    # que la sombra del salto se apago? Si si, el corte partio un movimiento.
    #
    # `lento` queda encendido `retardo` cuadros despues de cualquier salto (es su
    # propia sombra). Por eso un salto cuya vecindad ya esta contaminada por otro
    # salto no se juzga: se reporta aparte como no concluyente.
    # Solo se mira lo que pasaba ANTES del salto. Mirar tambien "despues" parecia
    # simetrico y no lo es: que el tablero se mueva DESPUES de un salto tambien
    # pasa cuando el corte es limpio y la transicion arranca sola un rato
    # despues, que es lo normal en el material. Medido en C2-02: el control
    # marcaba el paso 4 -> 5, y mirando los cuadros uno por uno (guardados en
    # work/C2/frames02/) el salto senalado NO era el empalme, era un escalon de
    # la propia animacion de entrada, 0.2 s adentro del segmento.
    c1, c1_dudosos = [], []
    for i in saltos:
        otros = [j for j in saltos if j != i and abs(j - i) <= retardo]
        antes = lento[i - 1] if i >= 1 and lento_valido[i - 1] else 0.0
        pos = i + retardo + 2
        despues = lento[pos] if pos < nf and lento_valido[pos] else 0.0
        if antes < UMBRAL_TRANSICION:
            continue
        registro = {"t": t(i), "salto": round(float(rapido[i]), 4),
                    "lento_antes": round(float(antes), 4),
                    "lento_despues": round(float(despues), 4),
                    "detalle": "el tablero ya se estaba moviendo antes de este "
                               "salto: el corte partio la transicion al medio"}
        if otros:
            registro["nota"] = ("hay otro salto a menos de medio segundo: la "
                                "medicion no puede separar las dos sombras")
            c1_dudosos.append(registro)
        else:
            c1.append(registro)

    # --- Pasos: tramos estables ---
    tramos_paso = []
    i = 0
    while i < nf:
        if pasos[i] == 0:
            i += 1
            continue
        j = i
        while j < nf and pasos[j] == pasos[i]:
            j += 1
        if (j - i) / fps >= 0.30:
            tramos_paso.append({"paso": int(pasos[i]), "desde": t(i), "hasta": t(j),
                                "duracion_s": round((j - i) / fps, 3), "i": [i, j]})
        i = j

    # --- C2 y C3: retroceso y salto de dos zonas ---
    c2, c3, c4 = [], [], []
    margen = int(0.60 * fps)
    for p, q in zip(tramos_paso, tramos_paso[1:]):
        salto = q["paso"] - p["paso"]
        if salto < 0:
            c2.append({"de": p["paso"], "a": q["paso"], "t": q["desde"]})
        elif salto > 1:
            c3.append({"de": p["paso"], "a": q["paso"], "t": q["desde"],
                       "zonas_salteadas": salto - 1})
        if salto != 0:
            k = q["i"][0]
            if not any(a - margen <= k <= b + margen for a, b in reales):
                c4.append({"de": p["paso"], "a": q["paso"], "t": q["desde"],
                           "detalle": "el tablero cambia de golpe: la transicion "
                                      "no esta en el video (normal si el corte "
                                      "cae justo entre dos bloques)"})

    vistos = sorted({tr["paso"] for tr in tramos_paso})
    faltan = ([n for n in range(1, args.pasos + 1) if n not in vistos]
              if args.pasos else [])

    layout = []
    for i in range(1, nf):
        if hay_tablero[i] != hay_tablero[i - 1]:
            layout.append({"t": t(i),
                           "a": "tablero" if hay_tablero[i] else "camara completa"})

    # --- Empalmes: solo dato (ver docstring: recall parcial) ---
    empalmes, mitad = [], VENTANA_MEDIANA // 2
    for i in range(1, nf):
        a, b = max(1, i - mitad), min(nf, i + mitad + 1)
        vecinos = np.concatenate([burbuja[a:i], burbuja[i + 1:b]])
        if len(vecinos) < 5:
            continue
        med = float(np.median(vecinos))
        if burbuja[i] >= PISO_EMPALME and burbuja[i] >= FACTOR_EMPALME * max(med, 0.02):
            if empalmes and i - empalmes[-1] <= 2:
                if burbuja[i] > burbuja[empalmes[-1]]:
                    empalmes[-1] = i
                continue
            empalmes.append(i)

    motivos = []
    if c1:
        motivos.append(f"{len(c1)} corte(s) caen ADENTRO de una transicion del tablero")
    if c2:
        motivos.append(f"{len(c2)} vez/veces el tablero salta HACIA ATRAS")
    if c3:
        motivos.append(f"{len(c3)} vez/veces el tablero avanza mas de una zona de golpe")
    if not ranuras:
        motivos.append("no encontre los puntos indicadores del tablero: los "
                       "controles de paso no se pudieron correr")

    veredicto = {"aprobado": not motivos,
                 "estado": "APROBADO" if not motivos else "RECHAZADO",
                 "motivos": motivos}

    reporte = {
        "veredicto": veredicto,
        "video": str(video),
        "duracion_s": round(dur, 3),
        "fps": round(fps, 3),
        "cuadros": nf,
        "geometria": {"pip": list(pip), "franja_puntos": list(franja),
                      "ranuras_detectadas": len(ranuras)},
        "umbrales": {
            "umbral_pix": UMBRAL_PIX, "retardo_s": RETARDO_S,
            "umbral_transicion": UMBRAL_TRANSICION, "umbral_salto": UMBRAL_SALTO,
            "lento_p50": round(float(np.median(lento)), 5),
            "lento_p99": round(float(np.percentile(lento, 99)), 5),
            "rapido_p99": round(float(np.percentile(rapido, 99)), 5),
        },
        "metricas": {
            "transiciones": len(reales), "cambios_instantaneos": len(instantaneas),
            "saltos": len(saltos), "empalmes_estimados": len(empalmes),
            "tramos_de_paso": len(tramos_paso), "pasos_vistos": vistos,
            "pasos_declarados": args.pasos, "pasos_que_no_aparecen": faltan,
        },
        "transiciones_s": [{"desde": t(a), "hasta": t(b),
                            "duracion_s": round((b - a) / fps, 3)} for a, b in reales],
        "cambios_instantaneos_s": [t(a) for a, _ in instantaneas],
        "saltos_s": [t(i) for i in saltos],
        "empalmes_estimados_s": [t(i) for i in empalmes],
        "pasos": [{k: tr[k] for k in ("paso", "desde", "hasta", "duracion_s")}
                  for tr in tramos_paso],
        "cambios_de_layout": layout,
        "c1_corte_en_transicion": c1,
        "c1_no_concluyentes": c1_dudosos,
        "c2_tablero_hacia_atras": c2,
        "c3_avance_de_dos": c3,
        "c4_cambio_sin_transicion": c4,
        "no_verificable_por_codigo": [
            "si lo que se dice corresponde a la zona del tablero que se muestra",
            "errores de contenido dentro de una zona del tablero",
            "una transicion que ya salia mal en el crudo",
            "los empalmes: el detector de la burbuja encuentra solo una parte",
        ],
    }
    destino = Path(args.salida)
    write_json(destino, reporte)

    m = reporte["metricas"]
    print(f"\nTransiciones del tablero : {m['transiciones']}")
    print(f"Cambios instantaneos     : {m['cambios_instantaneos']}")
    print(f"Saltos de tablero        : {m['saltos']}")
    print(f"Empalmes estimados       : {m['empalmes_estimados']} (dato, no control)")
    print(f"Puntos del tablero       : {len(ranuras)} ranuras - pasos vistos {vistos}"
          + (f" - no aparecen {faltan}" if faltan else ""))
    print(f"\n{'paso':>4}  {'desde':>8}  {'hasta':>8}  {'dur':>7}")
    for tr in reporte["pasos"]:
        print(f"{tr['paso']:>4}  {tr['desde']:>8.2f}  {tr['hasta']:>8.2f}  "
              f"{tr['duracion_s']:>7.2f}")
    for tr in reporte["transiciones_s"]:
        print(f"  transicion {tr['desde']:.2f}s -> {tr['hasta']:.2f}s "
              f"({tr['duracion_s']:.2f}s)")
    for l in layout:
        print(f"  layout {l['t']:.2f}s -> {l['a']}")
    for h in c4:
        print(f"  cambio sin transicion  {h['t']:.2f}s  paso {h['de']} -> {h['a']}")
    for h in c1_dudosos:
        print(f"  (no concluyente) salto en {h['t']:.2f}s con otro salto pegado")
    for h in c1:
        print(f"  CORTE EN TRANSICION  {h['t']:.2f}s  salto {h['salto']:.3f}  "
              f"lento antes {h['lento_antes']:.3f} / despues {h['lento_despues']:.3f}")
    for h in c2:
        print(f"  HACIA ATRAS   {h['t']:.2f}s  paso {h['de']} -> {h['a']}")
    for h in c3:
        print(f"  AVANCE DOBLE  {h['t']:.2f}s  paso {h['de']} -> {h['a']}")

    print("\n" + "=" * 70)
    print(f"VEREDICTO VISUAL: {veredicto['estado']}")
    for motivo in veredicto["motivos"]:
        print(f"  - {motivo}")
    print("NO verifica: " + " | ".join(reporte["no_verificable_por_codigo"]))
    print(f"-> {destino}")
    sys.exit(0 if veredicto["aprobado"] else 1)


if __name__ == "__main__":
    main()
