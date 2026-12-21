"""Verifica el ENTREGABLE: el MP4 final, no un paso intermedio.

Todo lo demas verifica etapas (el corte, la composicion). Esto agarra el
archivo que se publica y lo trata como una caja negra: lo unico que sabe es
el guion y que formato deberia tener.

Seis controles:
  1. Duracion: coincide con lo esperado dentro de una tolerancia.
  2. Resolucion y fps: el lienzo que corresponde al formato del crudo.
  3. Pista de audio presente.
  4. El audio NO es silencio: se mide energia real, no la existencia del stream.
     Un render mudo tiene pista de audio igual; sin medir, pasa.
  5. Ningun frame muestreado negro, y el video no esta congelado.
     Ojo con esto: una placa a pantalla completa es LEGITIMAMENTE estatica:
     dos frames seguidos identicos ahi no son un defecto, son el diseño. Lo que
     sí es defecto es que el a-roll se trabe. Por eso no se falla por un frame
     estatico suelto: se falla si casi nada se mueve en todo el video, o si hay
     una racha estatica mas larga que cualquier placa razonable.
     (Calibrado con evidencia: en el hook, los deltas del render coinciden con
     los del corte (0.13-0.25 vs 0.15-0.28), o sea que el video corre bien y
     un umbral alto los marcaba como congelados sin serlo.)
  6. Re-transcribiendo el render, lo que se escucha sigue siendo el guion.
  7. La capa grafica EXISTE. Sin este control los seis anteriores los cumple
     igual el corte pelado: misma duracion, misma resolucion, mismo audio,
     mismo guion: y el verificador firmaria APROBADO sobre un render que
     perdio todos los subtitulos y todas las placas. Se compara contra
     `reel_cortado.mp4`: si el entregable es casi identico al corte, no hay
     composicion encima.

Veredicto unico: se calcula una vez, se escribe en el JSON y se imprime de ese
mismo objeto. Si no aprueba, sale con codigo != 0.

Uso:  python scripts/verify_deliverable.py [--video output/reel_final.mp4]
Sale: work/verificacion_entregable.json   (exit 0 aprobado / 1 rechazado)
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

from common import OUTPUT, WORK, die, ffprobe, read_json, run, write_json
from speech_map import envolvente
from transcribe import transcribir

VIDEO = OUTPUT / "reel_final.mp4"
GUION = WORK / "guion-final.txt"
OUT = WORK / "verificacion_entregable.json"
TMP = WORK / "entregable"

TOLERANCIA_DUR = 1.0      # s de diferencia admitida contra lo esperado
MIN_FPS = 24
FRAMES_MUESTRA = 24       # cuantos instantes se miran
NEGRO_MAX = 12.0          # luma media por debajo de esto = frame negro
ESTATICO_MAX = 0.02       # delta por debajo de esto = el cuadro no cambió
MIN_FRACCION_MOVIMIENTO = 0.30   # si casi nada se mueve, el a-roll se trabó
MAX_RACHA_ESTATICA_S = 8.0       # ninguna placa razonable dura más que esto
SILENCIO_DB = -50.0       # energia media por encima de esto = hay audio
MIN_SIMILITUD = 0.85      # el guion contra lo que se escucha en el render
# Capa gráfica: cuánto tiene que diferir el entregable del corte pelado.
MIN_DELTA_GRAFICA = 6.0        # diferencia media (0-255) que deja un overlay
MIN_FRACCION_CON_GRAFICA = 0.70  # y en cuántas muestras tiene que verse
# Un entregable SIN banda de subtitulos tiene grafica intermitente por diseño:
# solo en los tramos donde hay un grafico. El 70% de arriba asume subtitulos
# casi permanentes, que es lo que hace que casi toda muestra difiera del corte.
# Este piso mas bajo NO afloja el control: lo que busca es una capa grafica
# AUSENTE, y eso da 0-5%, no 25%.
MIN_FRACCION_SIN_SUBS = 0.25


def normalizar(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def tokenizar(t: str) -> list[str]:
    return re.findall(r"[a-z0-9ñ]+", normalizar(t))


def leer_guion() -> list[str]:
    return [s.strip() for s in GUION.read_text(encoding="utf-8").splitlines()
            if s.strip() and not s.strip().startswith("#")]


def stats_frame(path: Path) -> tuple[float, list[int]]:
    """Luma media y una versión reducida, para comparar frames.

    64x64 y no 32x32: a 32 el micro-movimiento de una cara hablando se promedia
    y desaparece, y un video que corre bien parece congelado.
    """
    from PIL import Image, ImageStat
    with Image.open(path) as im:
        g = im.convert("L")
        media = ImageStat.Stat(g).mean[0]
        chico = g.resize((64, 64))
        datos = (chico.get_flattened_data() if hasattr(chico, "get_flattened_data")
                 else chico.getdata())
        return media, list(datos)


def diferencia(a: list[int], b: list[int]) -> float:
    """Diferencia media absoluta entre dos frames reducidos (0-255)."""
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def buscar_linea(linea: list[str], hablado: list[str]) -> float:
    objetivo = " ".join(linea)
    n = len(linea)
    mejor = 0.0
    for largo in sorted({max(1, int(n * f)) for f in (0.8, 0.9, 1.0, 1.1, 1.2)}):
        for i in range(0, max(1, len(hablado) - largo + 1)):
            r = SequenceMatcher(None, objetivo, " ".join(hablado[i:i + largo])).ratio()
            if r > mejor:
                mejor = r
    return mejor


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", default=str(VIDEO))
    ap.add_argument("--sin-subtitulos", action="store_true",
                    help="el entregable no lleva banda de subtítulos: la gráfica "
                         "es intermitente y el piso de cobertura es otro")
    ap.add_argument("--sin-asr", action="store_true",
                    help="declara el control del guion no aplicable (sin ASR "
                         "disponible) y baja el veredicto a APROBADO CON RESERVA")
    ap.add_argument("--esperado", type=float,
                    help="duración esperada en s (por defecto: la del corte)")
    # El corte de referencia estaba fijo en output/reel_cortado.mp4. Con varias
    # piezas en la misma carpeta, eso hace que el control mida contra el corte de
    # OTRO video: la duracion esperada sale mal y, peor, la comparacion de la
    # capa grafica da 100% porque son dos videos distintos: o sea, aprueba en
    # falso. Ahora se declara cual es el corte de ESTA pieza.
    ap.add_argument("--corte", default=str(OUTPUT / "reel_cortado.mp4"),
                    help="el corte sin componer de esta pieza (referencia)")
    args = ap.parse_args()

    video = Path(args.video)
    if not video.exists():
        die(f"No existe el entregable {video}. Corre el render primero.")

    fallas: list[str] = []
    metricas: dict = {}
    TMP.mkdir(parents=True, exist_ok=True)

    # ── 1. Duración ──
    meta = ffprobe(video)
    dur = float(meta["format"]["duration"])
    corte = Path(args.corte)
    esperado = args.esperado
    if esperado is None:
        esperado = float(ffprobe(corte)["format"]["duration"]) if corte.exists() else dur
    metricas["duracion_s"] = round(dur, 3)
    metricas["duracion_esperada_s"] = round(esperado, 3)
    if abs(dur - esperado) > TOLERANCIA_DUR:
        fallas.append(f"duración {dur:.2f}s difiere de la esperada {esperado:.2f}s "
                      f"en más de {TOLERANCIA_DUR}s")

    # ── 2. Resolución y fps ──
    v = next((s for s in meta["streams"] if s["codec_type"] == "video"), None)
    if v is None:
        fallas.append("el entregable no tiene pista de video")
        metricas["resolucion"] = None
    else:
        num, _, den = (v.get("avg_frame_rate") or "0/1").partition("/")
        fps = float(num) / float(den or 1) if float(den or 1) else 0.0
        metricas["resolucion"] = f"{v['width']}x{v['height']}"
        metricas["fps"] = round(fps, 2)
        metricas["codec_video"] = v["codec_name"]
        info = WORK / "source_info.json"
        if info.exists():
            d = read_json(info)["decision"]
            metricas["resolucion_esperada"] = f"{d['render_w']}x{d['render_h']}"
            if (v["width"], v["height"]) != (d["render_w"], d["render_h"]):
                fallas.append(f"resolución {v['width']}x{v['height']} ≠ "
                              f"{d['render_w']}x{d['render_h']} "
                              f"(la que corresponde a un {d['formato']})")
        if fps < MIN_FPS:
            fallas.append(f"fps {fps:.1f} por debajo de {MIN_FPS}")

    # ── 3. Pista de audio ──
    a = next((s for s in meta["streams"] if s["codec_type"] == "audio"), None)
    if a is None:
        fallas.append("el entregable NO tiene pista de audio")
        metricas["audio"] = None
    else:
        metricas["audio"] = (f"{a['codec_name']} {a['sample_rate']}Hz "
                             f"{a['channels']}ch")

        # ── 4. El audio no es silencio ──
        # Un render mudo igual trae pista de audio: hay que medir la energía.
        wav = TMP / "entregable_16k.wav"
        run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(video),
             "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)])
        vals, _ = envolvente(wav)
        orden = sorted(vals)
        pico = orden[int(len(orden) * 0.99)]
        media = sum(vals) / len(vals)
        metricas["audio_pico_db"] = round(pico, 2)
        metricas["audio_media_db"] = round(media, 2)
        metricas["audio_ventanas_con_señal"] = sum(1 for x in vals if x > SILENCIO_DB)
        if pico <= SILENCIO_DB:
            fallas.append(f"el audio es silencio (pico {pico:.1f} dB ≤ {SILENCIO_DB} dB)")

    # ── 5. Frames: ni negros ni congelados ──
    # Se toma cada instante y el siguiente cuadro: si son idénticos, se trabó.
    paso = dur / (FRAMES_MUESTRA + 1)
    negros, estaticos, muestras = [], [], []
    for i in range(1, FRAMES_MUESTRA + 1):
        t = paso * i
        f1, f2 = TMP / f"m{i}a.png", TMP / f"m{i}b.png"
        for p, ts in ((f1, t), (f2, t + 1.0 / 30.0)):
            run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                 "-ss", f"{ts:.3f}", "-i", str(video), "-frames:v", "1",
                 "-vf", "scale=270:-2", str(p)])
        luma, d1 = stats_frame(f1)
        _, d2 = stats_frame(f2)
        dif = diferencia(d1, d2)
        quieto = dif < ESTATICO_MAX
        muestras.append({"t": round(t, 3), "luma": round(luma, 2),
                         "delta_frame_siguiente": round(dif, 4),
                         "estatico": quieto})
        if luma < NEGRO_MAX:
            negros.append(round(t, 2))
        if quieto:
            estaticos.append(round(t, 2))

    con_movimiento = sum(1 for m in muestras if not m["estatico"])
    fraccion = con_movimiento / len(muestras) if muestras else 0.0
    # Racha estática más larga (muestras seguidas sin cambio × el paso).
    racha = mejor_racha = 0
    for m in muestras:
        racha = racha + 1 if m["estatico"] else 0
        mejor_racha = max(mejor_racha, racha)
    racha_s = mejor_racha * paso

    metricas["frames_muestreados"] = len(muestras)
    metricas["frames_negros"] = negros
    metricas["frames_estaticos"] = estaticos
    metricas["fraccion_con_movimiento"] = round(fraccion, 3)
    metricas["racha_estatica_s"] = round(racha_s, 2)
    if negros:
        fallas.append(f"{len(negros)} frame(s) negros en {negros}")
    if fraccion < MIN_FRACCION_MOVIMIENTO:
        fallas.append(f"solo {fraccion:.0%} de las muestras tiene movimiento "
                      f"(mínimo {MIN_FRACCION_MOVIMIENTO:.0%}): el video está congelado")
    if racha_s > MAX_RACHA_ESTATICA_S:
        fallas.append(f"racha estática de {racha_s:.1f}s (máximo "
                      f"{MAX_RACHA_ESTATICA_S}s): el video se trabó")

    # ── 7. La capa gráfica existe ──
    # Si el corte de referencia no dura lo mismo que el entregable, no es el
    # corte de esta pieza: comparar frame a frame contra otro video da 100% de
    # diferencia y el control aprobaria un render sin una sola placa encima.
    if corte.exists() and abs(float(ffprobe(corte)["format"]["duration"]) - dur) > TOLERANCIA_DUR:
        fallas.append(f"el corte de referencia ({corte.name}) dura "
                      f"{float(ffprobe(corte)['format']['duration']):.2f}s y el "
                      f"entregable {dur:.2f}s: no son la misma pieza, así que la "
                      f"comparación de la capa gráfica no significa nada. Pasa "
                      f"--corte con el corte de este video.")
        metricas["fraccion_con_grafica"] = None
    elif corte.exists() and corte.resolve() != video.resolve():
        deltas = []
        for i in range(1, FRAMES_MUESTRA + 1):
            t = paso * i
            fa, fb = TMP / f"g{i}f.png", TMP / f"g{i}c.png"
            for p, src in ((fa, video), (fb, corte)):
                run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                     "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1",
                     "-vf", "scale=270:-2", str(p)])
            _, da = stats_frame(fa)
            _, db = stats_frame(fb)
            deltas.append(round(diferencia(da, db), 2))
        con_grafica = sum(1 for d in deltas if d >= MIN_DELTA_GRAFICA)
        frac_g = con_grafica / len(deltas) if deltas else 0.0
        metricas["delta_contra_el_corte"] = deltas
        metricas["fraccion_con_grafica"] = round(frac_g, 3)
        piso_g = MIN_FRACCION_SIN_SUBS if args.sin_subtitulos else MIN_FRACCION_CON_GRAFICA
        if frac_g < piso_g:
            fallas.append(
                f"solo {frac_g:.0%} de las muestras difiere del corte pelado "
                f"(mínimo {piso_g:.0%}): el render perdió la "
                f"capa gráfica: es prácticamente el A-roll sin subtítulos ni placas")
    elif corte.exists():
        metricas["fraccion_con_grafica"] = 0.0
        fallas.append("el entregable ES el corte pelado (mismo archivo): no tiene "
                      "subtítulos, ni placas, ni ninguna capa gráfica encima")
    else:
        metricas["fraccion_con_grafica"] = None
        fallas.append(f"falta {corte}: sin él no se puede comprobar "
                      "que el entregable tenga la capa gráfica encima")

    # ── 6. Lo que se escucha sigue siendo el guion ──
    guion = leer_guion()
    lineas = []
    sin_asr = None
    if a is not None and args.sin_asr:
        # No se puede transcribir (cuenta caida, sin red, sin credito). El
        # control se declara NO APLICABLE y arrastra el veredicto a "con
        # reserva": callarlo dejaria un APROBADO liso, indistinguible de una
        # corrida donde el guion si se comprobo. Es el mismo criterio que el
        # control de audio del corte cuando hay cama de musica.
        sin_asr = "no aplicable: corrido con --sin-asr, el guion no se comprobó por ASR"
        print(f"Control 6 (guion por ASR): {sin_asr}")
    elif a is not None:
        print("Re-transcribiendo el entregable ...")
        data = transcribir(TMP / "entregable_16k.wav")
        # `words_final.json` puede traer envoltorio con el origen; aquí solo
        # interesa el texto, así que se usa la respuesta cruda.
        hablado = tokenizar(" ".join(w["text"] for w in (data.get("words") or [])))
        metricas["palabras_oidas"] = len(hablado)
        metricas["palabras_guion"] = len([t for l in guion for t in tokenizar(l)])
        faltan = []
        for n, l in enumerate(guion, 1):
            r = buscar_linea(tokenizar(l), hablado)
            ok = r >= MIN_SIMILITUD
            lineas.append({"linea": n, "similitud": round(r, 4),
                           "encontrada": ok, "texto": l})
            if not ok:
                faltan.append(n)
        if faltan:
            fallas.append(f"{len(faltan)} línea(s) del guion no se escuchan en el "
                          f"render: {faltan}")
        metricas["similitud_minima"] = round(min(l["similitud"] for l in lineas), 4) \
            if lineas else 0.0

    # ── Veredicto: una sola vez ──
    estado = "RECHAZADO" if fallas else ("APROBADO CON RESERVA" if sin_asr else "APROBADO")
    veredicto = {"aprobado": not fallas, "estado": estado, "motivos": fallas,
                 "reserva": sin_asr}

    reporte = {
        "veredicto": veredicto,
        "entregable": str(video),
        "tamaño_mb": round(int(meta["format"]["size"]) / 1024**2, 2),
        "umbrales": {
            "tolerancia_duracion_s": TOLERANCIA_DUR, "min_fps": MIN_FPS,
            "frames_muestra": FRAMES_MUESTRA, "negro_max_luma": NEGRO_MAX,
            "estatico_max_delta": ESTATICO_MAX,
            "min_fraccion_movimiento": MIN_FRACCION_MOVIMIENTO,
            "max_racha_estatica_s": MAX_RACHA_ESTATICA_S,
            "silencio_db": SILENCIO_DB,
            "min_similitud_linea": MIN_SIMILITUD,
        },
        "metricas": metricas,
        "lineas": lineas,
        "muestras_de_frame": muestras,
    }
    write_json(OUT, reporte)

    m = reporte["metricas"]
    print(f"\nEntregable : {video.name}  ({reporte['tamaño_mb']} MB)")
    print(f"Duración   : {m['duracion_s']}s (esperada {m['duracion_esperada_s']}s)")
    print(f"Video      : {m.get('resolucion')} @ {m.get('fps')} fps, {m.get('codec_video')}")
    print(f"Audio      : {m.get('audio')} · pico {m.get('audio_pico_db')} dB · "
          f"{m.get('audio_ventanas_con_señal')} ventanas con señal")
    print(f"Frames     : {m['frames_muestreados']} muestreados · "
          f"{len(m['frames_negros'])} negros · {m['fraccion_con_movimiento']:.0%} con "
          f"movimiento · racha estática máx {m['racha_estatica_s']}s "
          f"({len(m['frames_estaticos'])} estáticos = placas)")
    if m.get("fraccion_con_grafica") is not None:
        print(f"Gráfica    : {m['fraccion_con_grafica']:.0%} de las muestras difiere "
              f"del corte pelado (mínimo {piso_g:.0%}"
              f"{', sin subtítulos' if args.sin_subtitulos else ''})")
    if lineas:
        print(f"Guion      : {sum(1 for l in lineas if l['encontrada'])}/{len(lineas)} "
              f"líneas se escuchan · similitud mínima {m.get('similitud_minima')}")
    elif sin_asr:
        print(f"Guion      : {sin_asr}")

    v = reporte["veredicto"]
    print("\n" + "=" * 70)
    print(f"VEREDICTO: {v['estado']}")
    for motivo in v["motivos"]:
        print(f"  - {motivo}")
    if v.get("reserva"):
        print(f"  reserva: {v['reserva']}")
    print(f"-> {OUT}")
    sys.exit(0 if v["aprobado"] else 1)


if __name__ == "__main__":
    main()
