"""Verifica el video cortado. El que corta no aprueba: esto es independiente.

Independencia real:
  - **No lee `plan_corte.json`.** No sabe donde se corto ni por que.
  - Vuelve a transcribir el video YA CORTADO con AssemblyAI. La evidencia es
    audio nuevo, no el plan del que cortó.
  - No importa nada de `select_takes.py`. Usa su propio metodo de comparacion
    (busqueda por ventanas sobre la transcripcion nueva, no la programacion
    dinamica del selector), asi un error de aquel algoritmo no se auto-confirma.

Cuatro controles:
  1. **Cobertura por linea**: cada linea del guion tiene que estar en el audio.
  2. **Orden**: y tienen que estar en el orden del guion.
  3. **Texto sobrante**: un intento que sobrevivio al corte se delata como
     palabras de mas respecto del guion.
  4. **Trabas por texto**: grupos de 3+ palabras repetidos muy cerca. Tres y no
     dos: de a dos ("de la", "que el") salta con espanol normal.
  5. **Trabas por AUDIO**: este control existe porque los cuatro de arriba no
     alcanzaron. El ASR tapa las trabas: colapsa un intento fallido dentro de
     una palabra larguisima o directamente no lo transcribe, asi que un
     verificador que solo lee texto las aprueba. Este mira la energia del audio
     y busca dos sintomas que el texto no muestra:
       - fragmentos de habla cortos y aislados (un arranque trabado que quedo)
       - silencios internos largos (el respiro entre un intento y el siguiente)

Ademas escribe `words_final.json`: los timestamps de las palabras leidos del
video final. Es la fuente fiel para los subtitulos: mas confiable que remapear
la transcripcion del crudo, que arrastra los errores del ASR en las zonas donde
hubo trabas.

Un solo veredicto: se calcula una vez, se escribe en el JSON y se imprime desde
ese mismo objeto. La consola no puede decir algo distinto del archivo.
Si no aprueba, sale con codigo != 0.

Uso:  python scripts/verify_cut.py [--video output/reel_cortado.mp4]
Sale: work/verificacion.json   (exit 0 aprobado / 1 rechazado)
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

from common import OUTPUT, WORK, die, ffprobe, run, write_json
from speech_map import mapa_habla
from transcribe import transcribir

GUION = WORK / "guion-final.txt"
VIDEO = OUTPUT / "reel_cortado.mp4"
AUDIO = WORK / "audio" / "verificacion_16k_mono.wav"
OUT = WORK / "verificacion.json"
OUT_WORDS = WORK / "transcript" / "words_final.json"

# --- Umbrales de aprobacion ---
MIN_SIMILITUD_LINEA = 0.85   # cada linea del guion contra el audio nuevo
MAX_SOBRANTE = 0.10          # palabras de mas sobre el guion
MAX_PUNTA_COMIDA = 2         # palabras del guion que el corte puede comerse
                             # en la PUNTA de una linea antes de rechazar
VENTANA_TRABA = 12           # dos grupos de N_GRAMA iguales a <=12 palabras
N_GRAMA = 3
# Una traba corta ("simula un simula un") no produce ningun 3-grama repetido:
# hace falta mirar tambien pares pegados.
N_GRAMA_CORTO = 2
VENTANA_CORTA = 3            # solo pares casi adyacentes, si no salta con espanol normal
# Una TOMA ENTERA repetida queda lejos de si misma y VENTANA_TRABA no la ve.
# Cuanto mas larga la frase repetida, mas invisible se volvia. Un grupo largo
# repetido es sospechoso a CUALQUIER distancia.
N_GRAMA_LARGO = 6
# Audio
MAX_FRAGMENTO = 0.60         # habla mas corta que esto, si esta aislada, es traba
MIN_AISLAMIENTO = 0.32       # silencio a los lados que la deja "colgada"
MAX_SILENCIO_INTERNO = 0.65  # respiro entre dos intentos que sobrevivio al corte
# Cuanto puede hablar una persona sin ninguna pausa de 90 ms. Medido sobre los
# seis crudos del lote 0830: maximo real 6.46 s, p99 5.16 s (677 tramos).
MAX_TRAMO_SIN_PAUSA = 8.0    # mas que esto en un solo tramo ya no es habla
# Nota: un respiro de 0.3-0.5 s entre dos intentos NO se distingue por duracion
# de una pausa natural entre frases. Ese caso lo agarra el control de texto
# (N_GRAMA_LARGO a cualquier distancia), no este. Los controles se completan.


def normalizar(texto: str) -> str:
    t = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def tokenizar(texto: str) -> list[str]:
    return re.findall(r"[a-z0-9ñ]+", normalizar(texto))


def leer_guion(path: Path) -> list[str]:
    return [s.strip() for s in path.read_text(encoding="utf-8").splitlines()
            if s.strip() and not s.strip().startswith("#")]


def buscar_linea(linea: list[str], hablado: list[str]) -> tuple[float, int, int]:
    """Mejor ventana de `hablado` que se parece a `linea`.

    Metodo propio del verificador: barrido de ventanas de largo variable
    comparando cadenas de caracteres. Deliberadamente distinto del alineamiento
    del selector.
    """
    objetivo = " ".join(linea)
    n = len(linea)
    mejor = (0.0, 0, 0)
    largos = {max(1, int(n * f)) for f in (0.8, 0.9, 1.0, 1.1, 1.2)}
    for largo in sorted(largos):
        for i in range(0, max(1, len(hablado) - largo + 1)):
            cand = " ".join(hablado[i:i + largo])
            r = SequenceMatcher(None, objetivo, cand).ratio()
            if r > mejor[0]:
                mejor = (r, i, i + largo)
    return mejor


def puntas_comidas(toks: list[str], oido: list[str]) -> tuple[int, int]:
    """Cuantas palabras del arranque y del final de la linea NO estan en el audio.

    El control de similitud mira la linea entera y una linea de veinte palabras
    a la que le faltan las tres del final todavia puntua 0.90: aprueba. Pero un
    hook que termina en "ninguno de los cuatro" y se come "es una persona" esta
    roto, y roto justo donde se nota.

    Paso el 2026-09-05 con el hook 3 del martes: el reloj global del ASR ponia
    "es una persona" en 29.60-29.88 y el audio la tenia en 30.31-30.91, 0.7 s
    mas tarde. El corte terminaba en 30.16 y la frase quedaba cortada. Ningun
    control lo vio; este si.
    """
    if not toks:
        return 0, 0
    m = SequenceMatcher(None, toks, oido, autojunk=False).get_matching_blocks()
    bloques = [b for b in m if b.size]
    if not bloques:
        return len(toks), len(toks)
    cabeza = bloques[0].a
    cola = len(toks) - (bloques[-1].a + bloques[-1].size)
    return cabeza, cola


def _repetidos(hablado: list[str], n: int, ventana: int | None, etiqueta: str) -> list[dict]:
    """Grupos de n palabras repetidos dentro de `ventana` (None = sin límite)."""
    vistos: dict[tuple, int] = {}
    hallazgos = []
    for i in range(len(hablado) - n + 1):
        g = tuple(hablado[i:i + n])
        if g in vistos and (ventana is None or (i - vistos[g]) <= ventana):
            hallazgos.append({
                "tipo": etiqueta,
                "grupo": " ".join(g),
                "posiciones": [vistos[g], i],
                "distancia_palabras": i - vistos[g],
                "contexto": " ".join(hablado[max(0, vistos[g] - 3):i + n + 3]),
            })
        vistos[g] = i
    return hallazgos


def detectar_trabas(hablado: list[str], guion: list[str] | None = None,
                    descontadas: list | None = None) -> list[dict]:
    """Tres formas de repetición, porque una sola deja pasar las otras dos.

    - `N_GRAMA` (3) cerca: la traba clásica.
    - `N_GRAMA_CORTO` (2) pegado: "simula un simula un", que no genera 3-gramas.
    - `N_GRAMA_LARGO` (6) a cualquier distancia: una toma entera repetida queda
      lejos de sí misma y una ventana corta nunca la ve.

    Lo que el control busca es una toma que sobrevivio al corte: texto que esta
    en el video y NO estaba previsto. Por eso una repeticion que ya vive en el
    GUION no cuenta: ahi es figura, no traba. Pasa de verdad: "te tiene que dar
    informacion... pero ademas te tiene que dar acciones" es anafora escrita a
    proposito, y sin este descuento rechaza un corte perfecto. El descuento es
    exacto (mismo grupo repetido en el guion), no un umbral: si la repeticion no
    estaba escrita, sigue siendo traba.
    """
    trabas = _repetidos(hablado, N_GRAMA, VENTANA_TRABA, "grupo-3-cerca")
    trabas += _repetidos(hablado, N_GRAMA_CORTO, VENTANA_CORTA, "par-pegado")
    trabas += _repetidos(hablado, N_GRAMA_LARGO, None, "toma-repetida")

    if guion is not None:
        escrito = tokenizar(" ".join(guion))
        deliberadas = {t["grupo"] for n, v in ((N_GRAMA, VENTANA_TRABA),
                                               (N_GRAMA_CORTO, VENTANA_CORTA),
                                               (N_GRAMA_LARGO, None))
                       for t in _repetidos(escrito, n, v, "guion")}
        for t in trabas:
            if t["grupo"] in deliberadas:
                t["en_el_guion"] = True
        # Descontar NO es lo mismo que ocultar. Una repeticion que viene del
        # guion no rechaza el corte, pero se reporta igual: el guion lo escribi
        # yo reconstruyendolo del crudo, asi que "estaba en el guion" no prueba
        # que el creador la quiera. Callarla es como se colaron las frases
        # repetidas que el marco a mano.
        if descontadas is not None:
            descontadas.extend(t for t in trabas if t.get("en_el_guion"))
        trabas = [t for t in trabas if not t.get("en_el_guion")]
    # Un mismo tramo puede caer en más de una regla; se deja una por posición.
    unicos, vistos = [], set()
    for t in sorted(trabas, key=lambda x: (x["posiciones"][1], -len(x["grupo"]))):
        clave = t["posiciones"][1]
        if clave in vistos:
            continue
        vistos.add(clave)
        unicos.append(t)
    return unicos


def anomalias_de_audio(tramos: list[tuple[float, float]],
                       dur: float) -> tuple[list[dict], dict]:
    """Trabas leidas de la energia del audio, sin pasar por el ASR.

    Dos sintomas:
      - fragmento corto y aislado: un arranque trabado que quedo colgado.
      - silencio interno largo: el respiro entre dos intentos.

    Devuelve (hallazgos, estado_del_control).
    """
    hallazgos = []

    # Un solo tramo continuo tiene dos causas MUY distintas y hay que separarlas.
    #
    #  (a) Hay senal continua encima (una cama de musica, ruido parejo) que sube
    #      el piso y deja todo por encima del umbral. Ahi el control queda CIEGO
    #      y hay que decirlo: antes devolvia [] y se reportaba "0 trabas por
    #      audio" con la misma confianza que un analisis real.
    #  (b) La pieza es corta y se dijo de un saque, sin ninguna pausa de 90 ms.
    #      Eso es un hook normal, no una cama: el control no queda ciego, es que
    #      no hay ni un silencio donde una traba pudiera esconderse.
    #
    # Que las separa: cuanto puede hablar una persona sin pausar. Medido sobre
    # los seis crudos del lote 0830 (677 tramos de habla, ~34 min de material):
    # el tramo continuo mas largo es 6.46 s y el p99 es 5.16 s. MAX_TRAMO_SIN_PAUSA
    # deja margen sobre ese maximo medido. Un video de 45 s sin una sola pausa no
    # es habla: es una cama.
    if len(tramos) <= 1:
        if dur <= MAX_TRAMO_SIN_PAUSA:
            return [], {
                "estado": "sin_pausas",
                "detalle": f"la pieza dura {dur:.2f}s y se dice de un saque, sin "
                           f"ninguna pausa: no hay silencio donde pudiera "
                           f"esconderse una traba. El control de texto es el que "
                           f"queda de guardia.",
            }
        return [{
            "tipo": "control_no_aplicable",
            "inicio": 0.0, "fin": round(dur, 3), "duracion": round(dur, 3),
            "detalle": f"{dur:.2f}s de audio en un solo tramo continuo, y nadie "
                       f"habla más de {MAX_TRAMO_SIN_PAUSA:.0f}s sin pausar "
                       f"(¿música de fondo o ruido constante?): no se pueden "
                       f"medir fragmentos ni silencios. Este control queda "
                       f"CIEGO: verificar sobre la voz aislada.",
        }], {"estado": "no_aplicable", "detalle": "señal continua encima de la voz"}

    for i, (a, b) in enumerate(tramos):
        # En los bordes del video no hay vecino, pero el borde ES silencio: si
        # no se cuenta así, un resto pegado al arranque o al final: justo donde
        # lo deja un corte: queda sin mirar.
        antes = a - tramos[i - 1][1] if i > 0 else max(a, MIN_AISLAMIENTO)
        despues = (tramos[i + 1][0] - b if i + 1 < len(tramos)
                   else max(dur - b, MIN_AISLAMIENTO))
        if (b - a) <= MAX_FRAGMENTO and antes >= MIN_AISLAMIENTO and despues >= MIN_AISLAMIENTO:
            hallazgos.append({
                "tipo": "fragmento_aislado",
                "inicio": round(a, 3), "fin": round(b, 3),
                "duracion": round(b - a, 3),
                "silencio_antes": round(antes, 3), "silencio_despues": round(despues, 3),
                "detalle": f"habla de {b - a:.2f}s colgada entre silencios de "
                           f"{antes:.2f}s y {despues:.2f}s",
            })
    for (a1, b1), (a2, _) in zip(tramos, tramos[1:]):
        if (a2 - b1) >= MAX_SILENCIO_INTERNO:
            hallazgos.append({
                "tipo": "silencio_interno",
                "inicio": round(b1, 3), "fin": round(a2, 3),
                "duracion": round(a2 - b1, 3),
                "detalle": f"silencio de {a2 - b1:.2f}s en el medio "
                           f"(máximo {MAX_SILENCIO_INTERNO}s)",
            })
    hallazgos.sort(key=lambda h: h["inicio"])
    return hallazgos, {
        "estado": "ok",
        "detalle": f"{len(tramos)} tramos de habla medidos: hay silencios donde "
                   f"mirar y se miraron",
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", default=str(VIDEO))
    # Un crudo puede dar VARIAS versiones del mismo reel (`cut_variants.py`:
    # mismo cuerpo, hook distinto). Cada una se verifica contra SU guion, que
    # es el del cuerpo mas su propio hook. Sin esto, verificar la version 2
    # contra el guion entero reporta como faltantes los tres hooks que esa
    # version no lleva: y son faltantes correctos.
    ap.add_argument("--guion", default=str(GUION))
    ap.add_argument("--salida", default=None)
    ap.add_argument("--visto", default=None,
                    help="hallazgos de AUDIO que el que edita ya miro a mano, por "
                         "el segundo del video cortado que imprime el informe "
                         "(ej: 44.34). Se siguen listando, con su motivo, pero no "
                         "cuentan como traba. Es para lo que la regla no puede "
                         "explicar y una persona si: una aposicion entre comas "
                         "(\"...de todas las areas, el jefe, tiene...\") mide igual "
                         "que una traba y no lo es. Queda escrito en el doc del "
                         "dia, no se borra del informe.")
    args = ap.parse_args()

    video = Path(args.video)
    if not video.exists():
        die(f"No existe {video}. Corre antes: python scripts/apply_cut.py")
    guion_path = Path(args.guion)
    if not guion_path.exists():
        die(f"No existe {guion_path}")

    guion = leer_guion(guion_path)

    print(f"Verificando {video.name}: transcribiendo de nuevo (fuente independiente)...")
    AUDIO.parent.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(video),
         "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(AUDIO)])
    data = transcribir(AUDIO)

    palabras_nuevas = data.get("words") or []
    hablado = tokenizar(" ".join(w["text"] for w in palabras_nuevas))
    tokens_guion = [t for l in guion for t in tokenizar(l)]

    # --- 1 y 2: cobertura por linea y orden ---
    lineas, faltantes, posiciones = [], [], []
    for n, l in enumerate(guion, 1):
        toks = tokenizar(l)
        r, i, j = buscar_linea(toks, hablado)
        ok = r >= MIN_SIMILITUD_LINEA
        cabeza, cola = puntas_comidas(toks, hablado[i:j])
        lineas.append({
            "linea": n, "texto": l, "similitud": round(r, 4), "encontrada": ok,
            "posicion_palabra": i,
            "palabras_comidas_al_principio": cabeza,
            "palabras_comidas_al_final": cola,
            "oido": " ".join(hablado[i:j]),
        })
        if ok:
            posiciones.append((n, i))
        else:
            faltantes.append(n)

    desordenadas = [
        {"linea": b[0], "despues_de": a[0], "posicion": b[1], "posicion_anterior": a[1]}
        for a, b in zip(posiciones, posiciones[1:]) if b[1] < a[1]
    ]

    # --- 3: texto sobrante ---
    sobrante_abs = len(hablado) - len(tokens_guion)
    sobrante_rel = sobrante_abs / len(tokens_guion) if tokens_guion else 0.0

    # --- 4: trabas por texto ---
    repes_del_guion: list[dict] = []
    trabas = detectar_trabas(hablado, guion, repes_del_guion)

    # --- 5: trabas por audio (no pasa por el ASR) ---
    dur = float(ffprobe(video)["format"]["duration"])
    tramos, umbral_db = mapa_habla(AUDIO)
    audio_raro, estado_audio = anomalias_de_audio(tramos, dur)
    # Descontar NO es ocultar: el hallazgo se sigue reportando con su motivo,
    # marcado como revisado a mano. Igual que en verify_frases.py --visto.
    vistos = [float(x) for x in (args.visto or "").replace(" ", "").split(",") if x]
    audio_visto = [h for h in audio_raro
                   if any(abs(h["inicio"] - v) <= 1.0 for v in vistos)]
    for h in audio_visto:
        h["revisado_a_mano"] = True
    audio_raro = [h for h in audio_raro if not h.get("revisado_a_mano")]

    # Timestamps leidos del video final: insumo fiel para los subtitulos.
    # Se guarda de qué video salieron estos tiempos, con hash. Sin esto, nada
    # ata la transcripción al corte: si el corte cambia y no se regenera, la
    # composición se arma con timestamps de otro video y TODOS los subtítulos
    # quedan corridos sin que ningún control lo note.
    import hashlib
    h = hashlib.sha256(video.read_bytes()).hexdigest()[:16]
    write_json(OUT_WORDS, {
        "origen": {"video": video.name, "sha256_16": h,
                   "duracion_s": round(dur, 3), "palabras": len(palabras_nuevas)},
        "words": [
            {"text": w["text"], "start": round(w["start"] / 1000.0, 3),
             "end": round(w["end"] / 1000.0, 3), "confidence": w.get("confidence")}
            for w in palabras_nuevas
        ],
    })

    # --- Veredicto: se calcula UNA sola vez ---
    motivos = []
    if faltantes:
        motivos.append(f"{len(faltantes)} línea(s) del guion no están en el audio: "
                       f"{faltantes}")
    if desordenadas:
        motivos.append(f"{len(desordenadas)} línea(s) fuera de orden: "
                       f"{[d['linea'] for d in desordenadas]}")
    cortadas = [l for l in lineas
                if l["encontrada"]
                and (l["palabras_comidas_al_principio"] > MAX_PUNTA_COMIDA
                     or l["palabras_comidas_al_final"] > MAX_PUNTA_COMIDA)]
    if cortadas:
        motivos.append(
            f"{len(cortadas)} línea(s) con la punta comida por el corte: "
            + "; ".join(f"linea {l['linea']} (le faltan "
                        f"{l['palabras_comidas_al_principio']} al principio y "
                        f"{l['palabras_comidas_al_final']} al final)"
                        for l in cortadas))
    if sobrante_rel > MAX_SOBRANTE:
        motivos.append(f"sobra {sobrante_rel:.1%} de texto sobre el guion "
                       f"(máximo {MAX_SOBRANTE:.0%}): quedó un intento sin cortar")
    if trabas:
        motivos.append(f"{len(trabas)} traba(s) por texto: grupos de {N_GRAMA} "
                       f"palabras repetidos a menos de {VENTANA_TRABA} palabras")
    if audio_raro:
        cuenta = {}
        for h in audio_raro:
            cuenta[h["tipo"]] = cuenta.get(h["tipo"], 0) + 1
        motivos.append(f"{len(audio_raro)} traba(s) por audio: "
                       + ", ".join(f"{v} {k}" for k, v in sorted(cuenta.items())))

    veredicto = {
        "aprobado": not motivos,
        "estado": "APROBADO" if not motivos else "RECHAZADO",
        "motivos": motivos,
    }

    reporte = {
        "veredicto": veredicto,          # <- unica fuente de verdad
        "control_de_audio": estado_audio,
        "video": str(video),
        "duracion_s": round(dur, 3),
        "umbrales": {
            "min_similitud_linea": MIN_SIMILITUD_LINEA,
            "max_sobrante": MAX_SOBRANTE,
            "max_punta_comida": MAX_PUNTA_COMIDA,
            "n_grama": N_GRAMA,
            "ventana_traba": VENTANA_TRABA,
            "max_fragmento_s": MAX_FRAGMENTO,
            "min_aislamiento_s": MIN_AISLAMIENTO,
            "max_silencio_interno_s": MAX_SILENCIO_INTERNO,
            "max_tramo_sin_pausa_s": MAX_TRAMO_SIN_PAUSA,
            "umbral_habla_db": round(umbral_db, 2),
        },
        "metricas": {
            "lineas_guion": len(guion),
            "lineas_encontradas": len(guion) - len(faltantes),
            "palabras_guion": len(tokens_guion),
            "palabras_oidas": len(hablado),
            "sobrante_palabras": sobrante_abs,
            "sobrante_relativo": round(sobrante_rel, 4),
            "similitud_minima": round(min(l["similitud"] for l in lineas), 4) if lineas else 0,
            "trabas_texto": len(trabas),
            "trabas_audio": len(audio_raro),
            "tramos_de_habla": len(tramos),
        },
        "lineas": lineas,
        "desordenadas": desordenadas,
        "trabas_detectadas": trabas,
        "repeticiones_que_vienen_del_guion": repes_del_guion,
        "audio_revisado_a_mano": audio_visto,
        "anomalias_de_audio": audio_raro,
        "transcripcion_del_cortado": " ".join(w["text"] for w in palabras_nuevas),
    }
    destino = Path(args.salida) if args.salida else OUT
    write_json(destino, reporte)

    # --- Consola: se imprime desde el MISMO objeto que se guardo ---
    m = reporte["metricas"]
    print(f"\nDuración del cortado: {reporte['duracion_s']:.2f}s")
    print(f"Palabras: {m['palabras_oidas']} oídas vs {m['palabras_guion']} del guion "
          f"({m['sobrante_relativo']:+.1%})")
    print(f"Trabas: {m['trabas_texto']} por texto · {m['trabas_audio']} por audio "
          f"({m['tramos_de_habla']} tramos de habla)\n")
    print(f"{'línea':>5}  {'sim':>6}  {'pos':>4}  estado")
    for l in reporte["lineas"]:
        print(f"{l['linea']:>5}  {l['similitud']:>6.3f}  {l['posicion_palabra']:>4}  "
              f"{'ok' if l['encontrada'] else 'NO ENCONTRADA'}   {l['texto'][:60]}")
    for t in reporte["trabas_detectadas"]:
        print(f"\n  TRABA(texto) '{t['grupo']}' a {t['distancia_palabras']} palabras: "
              f"...{t['contexto']}...")
    for h in reporte["anomalias_de_audio"]:
        print(f"  TRABA(audio) {h['inicio']:.2f}s → {h['fin']:.2f}s  "
              f"[{h['tipo']}] {h['detalle']}")
    for h in reporte["audio_revisado_a_mano"]:
        print(f"  audio {h['inicio']:.2f}s → {h['fin']:.2f}s  [{h['tipo']}] "
              f"{h['detalle']}: REVISADO A MANO (--visto), no cuenta como traba")
    if estado_audio["estado"] == "sin_pausas":
        print(f"  Trabas por audio: no aplica: {estado_audio['detalle']}")

    if repes_del_guion:
        print(f"\n  ⚠️  {len(repes_del_guion)} repetición(es) que YA venían en "
              f"el guion (no rechazan, pero revísalas):")
        for r in repes_del_guion:
            print(f"      «{r['grupo']}» a {r['distancia_palabras']} palabras")
            print(f"        ...{r['contexto'][:150]}...")

    v = reporte["veredicto"]
    print("\n" + "=" * 70)
    print(f"VEREDICTO: {v['estado']}")
    for motivo in v["motivos"]:
        print(f"  - {motivo}")
    print(f"-> {destino}")

    sys.exit(0 if v["aprobado"] else 1)


if __name__ == "__main__":
    main()
