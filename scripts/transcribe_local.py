"""Transcribe el audio en LOCAL con faster-whisper. Mismo contrato que transcribe.py.

Es el plan B sin costo: sirve si no tienes cuenta en AssemblyAI o no quieres
gastar. Sin transcripción no se puede cortar un crudo: todo el recorrido arranca
ahí. No reemplaza a `transcribe.py`: escribe EXACTAMENTE el mismo
`work/transcript/words.json` (lista de {text, start, end, confidence} en
segundos), asi que `select_takes.py`, `refine_takes.py`, `clean_cut.py` y
`build_composition.py` no se enteran de cual de los dos corrio.

## Que se conserva del contrato

`disfluencies=True` en AssemblyAI no se toca porque las muletillas y las
repeticiones son la señal con la que despues se elige que toma sirve. Whisper no
tiene ese flag: al reves, por diseño "limpia" el texto y se come los "eh" y los
tartamudeos. Se compensa donde se puede:

  - `condition_on_previous_text=False`: sin esto, Whisper arrastra el contexto
    de lo ya transcrito y ante 10 tomas de la misma frase entra en bucle o las
    resume en una. Justo lo que NO queremos: cada toma tiene que aparecer.
  - `vad_filter` apagado: el VAD recorta los bordes de habla, y los bordes son
    de donde `refine_takes.py` saca las trabas.
  - sin `initial_prompt`: un prompt sesga hacia el texto esperado y ahi se
    pierde la diferencia entre una toma buena y una trabada.

Aun asi la transcripcion sale MAS limpia que la de AssemblyAI. Consecuencia
practica, y hay que tenerla presente: los timestamps y el conteo de tomas siguen
sirviendo, pero el material de muletillas es mas pobre.

## Modelo

Para que los verificadores (que re-transcriben el video cortado) también corran
en local, pon TRANSCRIPCION=local en el .env.

`large-v3` en CPU con `int8` corre en una computadora sin GPU. Se puede
forzar otro con --modelo. El primero baja pesos (~1.5 GB) a la cache de
HuggingFace; despues es local y sin red.

Uso:  python scripts/transcribe_local.py [ruta_audio] [--modelo large-v3]
Sale: work/transcript/whisper_raw.json   (segmentos completos)
      work/transcript/words.json         (palabras con timestamps, en segundos)
"""
from __future__ import annotations

import argparse
import time
from pathlib import Path

from common import WORK, die, write_json

AUDIO = WORK / "audio" / "audio_16k_mono.wav"
RAW = WORK / "transcript" / "whisper_raw.json"
WORDS = WORK / "transcript" / "words.json"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("audio", nargs="?", default=str(AUDIO))
    ap.add_argument("--modelo", default="large-v3")
    ap.add_argument("--idioma", default="es")
    args = ap.parse_args()

    audio = Path(args.audio)
    if not audio.exists():
        die(f"No existe {audio}. Corre primero: python scripts/extract_audio.py")

    try:
        from faster_whisper import WhisperModel
    except ImportError:
        die("Falta faster-whisper. Instala: pip install faster-whisper")

    print(f"Cargando {args.modelo} (CPU/int8) ...")
    t0 = time.time()
    modelo = WhisperModel(args.modelo, device="cpu", compute_type="int8")

    print(f"Transcribiendo {audio.name} ...")
    segmentos, info = modelo.transcribe(
        str(audio),
        language=args.idioma,
        word_timestamps=True,      # sin esto no hay timestamps por palabra
        condition_on_previous_text=False,  # ver docstring: tomas repetidas
        vad_filter=False,          # los bordes de habla los necesita refine_takes
        beam_size=5,
    )

    palabras: list[dict] = []
    crudos: list[dict] = []
    for seg in segmentos:
        crudos.append({"id": seg.id, "start": round(seg.start, 3),
                       "end": round(seg.end, 3), "text": seg.text})
        for w in (seg.words or []):
            texto = w.word.strip()
            if not texto:
                continue
            palabras.append({
                "text": texto,
                "start": round(w.start, 3),
                "end": round(w.end, 3),
                "confidence": round(float(w.probability), 6),
            })
        # Feedback en vivo: una transcripcion larga en CPU tarda, y sin esto
        # parece colgada.
        if len(crudos) % 20 == 0:
            print(f"  {fmt(seg.end)} · {len(palabras)} palabras", flush=True)

    if not palabras:
        die("La transcripción salió vacía.")

    write_json(RAW, {"motor": f"faster-whisper/{args.modelo}",
                     "idioma": info.language,
                     "prob_idioma": round(float(info.language_probability), 4),
                     "duracion_s": round(float(info.duration), 3),
                     "segmentos": crudos})
    write_json(WORDS, palabras)

    dur = palabras[-1]["end"]
    print(f"\nMotor     : faster-whisper/{args.modelo} (local, sin red)")
    print(f"Idioma    : {info.language} (prob {info.language_probability:.2f})")
    print(f"Palabras  : {len(palabras)} · última en {fmt(dur)}")
    print(f"Tardó     : {time.time() - t0:.0f}s")
    print(f"\n-> {RAW}")
    print(f"-> {WORDS}")


def fmt(s: float) -> str:
    return f"{int(s // 60)}:{s % 60:06.3f}"


if __name__ == "__main__":
    main()
