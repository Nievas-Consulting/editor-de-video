"""Verifica un corte de limpieza. El que cortó no aprueba: esto vuelve a mirar.

En el modo limpieza no hay guion contra el que comparar, así que la pregunta no
es "¿se dijo lo que tenía que decirse?" sino la inversa:

    **¿Sigue estando TODO lo que se había dicho?**

Un cortador de silencios falla de una sola manera grave: comerse habla. Este
script lo busca con evidencia nueva: re-transcribe el video ya cortado y
alinea ese texto contra la transcripción del crudo, palabra por palabra. No lee
`plan_corte.json` ni importa nada de `clean_cut.py`, así que un error del
cortador no puede auto-confirmarse.

Tres controles:
  1. **Palabras perdidas**: alineación contra el crudo. Es el que importa.
  2. **Duración**: lo cortado tiene que medir lo que el plan dijo.
  3. **Silencios que quedaron**: si el corte no hizo su trabajo, se ve aquí.

Uso:  python scripts/verify_clean.py [--video output/limpio.mp4]
Sale: work/verificacion_limpieza.json  ·  exit 1 si no aprueba
"""
from __future__ import annotations

import argparse
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

from common import OUTPUT, WORK, die, ffprobe, fmt_ts, read_json, run, write_json
from speech_map import mapa_habla
from transcribe import transcribir

VIDEO = OUTPUT / "limpio.mp4"
AUDIO = WORK / "audio" / "verificacion_limpieza_16k.wav"
WORDS_CRUDO = WORK / "transcript" / "words.json"
PLAN = WORK / "plan_corte.json"
SALIDA = WORK / "verificacion_limpieza.json"

# Un ASR no devuelve dos veces exactamente lo mismo: al cortar cambia el
# contexto y alguna palabra se escribe distinto o se pierde en un borde. Un 1%
# es ruido del reconocedor; más que eso es habla cortada.
MAX_PERDIDA = 0.01
TOLERANCIA_DURACION = 1.5
# Cuánto silencio se acepta que haya sobrevivido, más allá de los protegidos.
SILENCIO_ACEPTABLE = 3.0


def normalizar(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return "".join(c if c.isalnum() or c.isspace() else " " for c in t)


def tokens(texto: str) -> list[str]:
    return normalizar(texto).split()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", default=str(VIDEO))
    args = ap.parse_args()

    video = Path(args.video)
    if not video.exists():
        die(f"No existe {video}. Corre antes: python scripts/apply_cut.py")
    for p in (WORDS_CRUDO, PLAN):
        if not p.exists():
            die(f"No existe {p}")

    plan = read_json(PLAN)
    datos = read_json(WORDS_CRUDO)
    palabras_crudo = datos["words"] if isinstance(datos, dict) else datos
    del_crudo = tokens(" ".join(w["text"] for w in palabras_crudo))

    print(f"Verificando {video.name}: transcribiendo de nuevo "
          f"(fuente independiente)...")
    AUDIO.parent.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(video),
         "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(AUDIO)])
    data = transcribir(AUDIO)
    palabras_cortado = data.get("words") or []
    del_cortado = tokens(" ".join(w["text"] for w in palabras_cortado))

    dur = round(float(ffprobe(video)["format"]["duration"]), 3)
    esperada = plan["resumen"]["duracion_final_s"]

    # ── 1. ¿Se perdió habla? ──
    # autojunk=False: con listas largas el heurístico de difflib marca como
    # "basura" las palabras frecuentes (los artículos) y la alineación se
    # desarma justo donde más importa.
    sm = SequenceMatcher(None, del_crudo, del_cortado, autojunk=False)
    conservadas = sum(b.size for b in sm.get_matching_blocks())
    perdidas = len(del_crudo) - conservadas
    fraccion = perdidas / max(1, len(del_crudo))

    # Dónde se perdieron, para poder ir a mirar
    huecos = []
    for etiqueta, i1, i2, _, _ in sm.get_opcodes():
        if etiqueta in ("delete", "replace") and i2 - i1 >= 3:
            t = palabras_crudo[min(i1, len(palabras_crudo) - 1)]["start"]
            huecos.append({"t_crudo": round(t, 2), "palabras": i2 - i1,
                           "texto": " ".join(del_crudo[i1:i2])[:90]})
    huecos.sort(key=lambda h: -h["palabras"])

    # ── 2. ¿Mide lo que dijo el plan? ──
    desvio = abs(dur - esperada)

    # ── 3. ¿Quedaron silencios largos? ──
    tramos, _ = mapa_habla(AUDIO)
    sobrantes = []
    for (_, a_fin), (b_ini, _) in zip(tramos, tramos[1:]):
        h = b_ini - a_fin
        if h > SILENCIO_ACEPTABLE:
            sobrantes.append({"t": round(a_fin, 2), "silencio_s": round(h, 2)})

    protegidos = plan["resumen"].get("silencios_protegidos", 0)

    # ── Veredicto: UNO SOLO, y es el que se guarda ──
    motivos = []
    if fraccion > MAX_PERDIDA:
        motivos.append(f"se perdieron {perdidas} palabras ({fraccion * 100:.2f}%), "
                       f"el límite es {MAX_PERDIDA * 100:.0f}%")
    if desvio > TOLERANCIA_DURACION:
        motivos.append(f"dura {dur:.1f}s y el plan decía {esperada:.1f}s "
                       f"(desvío {desvio:.1f}s)")
    if len(sobrantes) > protegidos:
        motivos.append(f"quedaron {len(sobrantes)} silencios de más de "
                       f"{SILENCIO_ACEPTABLE}s y solo {protegidos} estaban protegidos")
    aprobado = not motivos

    print(f"\nDuración   : {fmt_ts(dur)} (plan: {fmt_ts(esperada)}, "
          f"desvío {desvio:.2f}s)")
    print(f"Palabras   : {conservadas} de {len(del_crudo)} del crudo se siguen "
          f"oyendo ({100 * (1 - fraccion):.2f}%)")
    if huecos:
        print(f"Perdidas   : {len(huecos)} tramo(s) de 3+ palabras. Los mayores:")
        for h in huecos[:5]:
            print(f"             {fmt_ts(h['t_crudo'])} · {h['palabras']} palabras "
                  f"· «{h['texto']}»")
    print(f"Silencios  : {len(sobrantes)} de más de {SILENCIO_ACEPTABLE}s "
          f"({protegidos} protegidos a propósito)")

    reporte = {
        "veredicto": {"aprobado": aprobado,
                      "estado": "APROBADO" if aprobado else "RECHAZADO",
                      "motivos": motivos},
        "video": str(video),
        "umbrales": {"max_perdida": MAX_PERDIDA,
                     "tolerancia_duracion_s": TOLERANCIA_DURACION,
                     "silencio_aceptable_s": SILENCIO_ACEPTABLE},
        "metricas": {
            "duracion_s": dur, "duracion_esperada_s": esperada, "desvio_s": round(desvio, 3),
            "palabras_crudo": len(del_crudo), "palabras_cortado": len(del_cortado),
            "conservadas": conservadas, "perdidas": perdidas,
            "fraccion_perdida": round(fraccion, 5),
            "silencios_sobrantes": sobrantes[:40],
            "silencios_protegidos": protegidos,
        },
        "huecos": huecos[:40],
    }
    write_json(SALIDA, reporte)

    print(f"\n{'=' * 70}")
    print(f"VEREDICTO: {reporte['veredicto']['estado']}")
    for m in motivos:
        print(f"  - {m}")
    print(f"-> {SALIDA}")
    if not aprobado:
        sys.exit(1)


if __name__ == "__main__":
    main()
