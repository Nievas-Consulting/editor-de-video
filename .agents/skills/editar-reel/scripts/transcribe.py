"""Transcribe el audio con AssemblyAI: español, palabra por palabra, SUCIA.

Clave: la lee de .env (ASSEMBLYAI_API_KEY). Nunca por argumento.

disfluencies=True es deliberado y NO se toca: el crudo tiene varias tomas de
cada frase, y las muletillas ("eh", "este") junto con las repeticiones son
justamente la señal que despues se usa para elegir que toma sirve y donde
cortar. Una transcripcion limpia deja el material sin material.

Uso:  python scripts/transcribe.py [ruta_audio]
Sale: work/transcript/assemblyai_raw.json   (respuesta completa)
      work/transcript/words.json            (palabras con timestamps, en segundos)
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import requests

from common import WORK, die, load_env, run, write_json

API = "https://api.assemblyai.com/v2"
AUDIO = WORK / "audio" / "audio_16k_mono.wav"
RAW = WORK / "transcript" / "assemblyai_raw.json"
WORDS = WORK / "transcript" / "words.json"

# El modelo se nombra siempre: si no, AssemblyAI usa el que tenga por defecto ese dia, y algunos
# (Universal-3 Pro y 3.5 Pro) sacan las muletillas y las repeticiones, que son justo lo que el corte
# necesita. AssemblyAI-STT-3.7 las conserva (tambien los arranques falsos) y trae espanol. Antes de
# cambiarlo, se mira en su documentacion que el modelo nuevo conserve las muletillas:
# https://www.assemblyai.com/docs/getting-started/models
MODELO_ASSEMBLYAI = "assemblyai-stt-3-7"

PARAMS = {
    "speech_models": [MODELO_ASSEMBLYAI],
    "language_code": "es",
    "disfluencies": True,   # NO cambiar: necesitamos las muletillas y repeticiones
    "punctuate": True,
    "format_text": True,
}


SOLO_AUDIO = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".opus", ".aac"}
INTENTOS_SUBIDA = 3


def como_audio(path: Path) -> Path:
    """Devuelve un audio subible. Si le pasan un video, lo extrae primero.

    El ASR solo necesita la pista de voz a 16 kHz mono. Subir el video entero
    manda cientos de veces más bytes por el mismo resultado: con un crudo de
    2.1 GB la conexión se corta a mitad de camino y no hay reintento que valga.
    Este control existe porque pasó.
    """
    if path.suffix.lower() in SOLO_AUDIO:
        return path
    destino = WORK / "audio" / f"{path.stem}_para_asr_16k.wav"
    # El cache se indexa por NOMBRE, y un entregable conserva el nombre cuando
    # se vuelve a cortar. Sin comparar fechas, pedir la transcripcion del video
    # nuevo devuelve el audio del viejo EN SILENCIO, y la verificacion aprueba
    # un archivo que nunca escucho. Paso el 2026-08-31 verificando el recorte de
    # C2: el MP4 duraba 292.87 s y el ASR devolvia palabras hasta 299.1 s.
    # Y la fecha sola tampoco alcanza: dos videos DISTINTOS con el mismo nombre (el anuncio MAPA
    # del 28/09 y el corte del lote, ambos `mapa_cuerpo.mp4`) comparten el cache, y si el otro se
    # extrajo despues, el viejo pasa por nuevo. Paso el 2026-10-03: el corte duraba 56 s y el ASR
    # devolvia palabras hasta 64,7 s. Al lado del wav queda de que archivo salio.
    ficha = destino.with_suffix(".origen.json")
    origen = {"ruta": str(path.resolve()), "bytes": path.stat().st_size, "mtime": path.stat().st_mtime}
    if destino.exists() and destino.stat().st_size > 0:
        previo = json.loads(ficha.read_text(encoding="utf-8")) if ficha.exists() else None
        if previo == origen:
            print(f"Uso el audio ya extraído de {path.name}: {destino.name}")
            return destino
        print(f"{destino.name} no sale de este {path.name}: lo extraigo de nuevo.")
    print(f"{path.name} es video ({path.stat().st_size / 1024**3:.1f} GB): "
          f"extraigo el audio antes de subir.")
    destino.parent.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(path),
         "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(destino)])
    ficha.write_text(json.dumps(origen), encoding="utf-8")
    return destino


def upload(path: Path, headers: dict) -> str:
    path = como_audio(path)
    size_mb = path.stat().st_size / 1024**2
    print(f"Subiendo {path.name} ({size_mb:.1f} MB) a AssemblyAI ...")
    for intento in range(1, INTENTOS_SUBIDA + 1):
        try:
            with path.open("rb") as fh:
                r = requests.post(f"{API}/upload", headers=headers,
                                  data=fh, timeout=1800)
            r.raise_for_status()
            return r.json()["upload_url"]
        except requests.exceptions.RequestException as e:
            if intento == INTENTOS_SUBIDA:
                die(f"La subida falló {INTENTOS_SUBIDA} veces: {e}")
            espera = 5 * intento
            print(f"  intento {intento} falló ({type(e).__name__}); "
                  f"reintento en {espera}s")
            time.sleep(espera)
    die("inalcanzable")


def submit(audio_url: str, headers: dict) -> str:
    payload = {"audio_url": audio_url, **PARAMS}
    r = requests.post(f"{API}/transcript", headers=headers, json=payload, timeout=60)
    if r.status_code >= 400:
        die(f"AssemblyAI rechazo el pedido ({r.status_code}): {r.text}")
    tid = r.json()["id"]
    print(f"Transcripcion encolada: {tid}  ({MODELO_ASSEMBLYAI}, es, disfluencies=on, word timestamps)")
    return tid


def poll(tid: str, headers: dict, every: int = 5) -> dict:
    waited = 0
    while True:
        r = requests.get(f"{API}/transcript/{tid}", headers=headers, timeout=60)
        r.raise_for_status()
        data = r.json()
        status = data["status"]
        if status == "completed":
            print(f"Listo en ~{waited}s.")
            return data
        if status == "error":
            die(f"AssemblyAI: {data.get('error')}")
        time.sleep(every)
        waited += every
        if waited % 30 == 0:
            print(f"  ... {status} ({waited}s)")


def transcribir(audio: Path) -> dict:
    """Transcribe un archivo y devuelve la respuesta cruda de AssemblyAI.

    Punto de entrada para otros scripts (los verificadores la usan para
    re-transcribir el video ya cortado). Con TRANSCRIPCION=local en el .env,
    todo el recorrido transcribe en tu computadora con faster-whisper, sin
    costo, y devuelve la misma forma (palabras con tiempos en milisegundos).
    """
    import os
    load_env()
    if os.environ.get("TRANSCRIPCION", "").strip().lower() == "local":
        return transcribir_local(Path(audio))
    if not os.environ.get("ASSEMBLYAI_API_KEY"):
        die("Falta ASSEMBLYAI_API_KEY en .env. Si prefieres transcribir en tu computadora y sin costo "
            "(más lento), pon TRANSCRIPCION=local en el .env.")
    headers = {"authorization": os.environ["ASSEMBLYAI_API_KEY"]}
    if not Path(audio).exists():
        die(f"No existe {audio}")
    return poll(submit(upload(Path(audio), headers), headers), headers)


_MODELO_LOCAL: dict = {}


def transcribir_local(audio: Path) -> dict:
    """El plan B sin costo: faster-whisper en tu computadora, con la forma de AssemblyAI."""
    if not audio.exists():
        die(f"No existe {audio}")
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        die("Falta faster-whisper para transcribir en local. Instala: pip install faster-whisper")
    import os
    nombre = os.environ.get("MODELO_WHISPER", "medium")   # o large-v3-turbo: precision de modelo grande, velocidad parecida a medium (probarlo con tu audio)
    if _MODELO_LOCAL.get("nombre") != nombre:            # se carga una sola vez por corrida
        _MODELO_LOCAL.update(nombre=nombre, modelo=WhisperModel(nombre, device="cpu", compute_type="int8"))
    modelo = _MODELO_LOCAL["modelo"]
    print(f"Transcribiendo en local {audio.name} ...", flush=True)
    segmentos, _ = modelo.transcribe(str(audio), language="es", word_timestamps=True,
                                     condition_on_previous_text=False, vad_filter=False, beam_size=5)
    palabras = []
    for seg in segmentos:
        for w in (seg.words or []):
            if w.word.strip():
                palabras.append({"text": w.word.strip(), "start": int(round(w.start * 1000)),
                                 "end": int(round(w.end * 1000)), "confidence": round(float(w.probability), 6)})
    conf = sum(w["confidence"] for w in palabras) / len(palabras) if palabras else None
    return {"motor": "faster-whisper local", "text": " ".join(w["text"] for w in palabras),
            "words": palabras, "confidence": conf}


def main() -> None:
    audio = Path(sys.argv[1]) if len(sys.argv) > 1 else AUDIO
    if not audio.exists():
        die(f"No existe {audio}. Corre antes: python scripts/extract_audio.py")

    data = transcribir(audio)
    write_json(RAW, data)

    words = [
        {
            "text": w["text"],
            "start": w["start"] / 1000.0,   # ms -> s
            "end": w["end"] / 1000.0,
            "confidence": w.get("confidence"),
        }
        for w in (data.get("words") or [])
    ]
    write_json(WORDS, words)

    dur = words[-1]["end"] if words else 0
    print(f"-> {RAW}")
    print(f"-> {WORDS}  ({len(words)} palabras, hasta {dur:.1f}s)")
    print(f"   Confianza media: {data.get('confidence')}")
    usado = data.get("speech_model_used") or data.get("speech_model")
    if usado:
        print(f"   Modelo: {usado}")
    # Control: un crudo hablado de mas de un minuto sin una sola muletilla ni un arranque cortado
    # ("le-") casi seguro vino limpio (otro modelo, o el parametro cambio). Sin esa senal el corte
    # elige mal las tomas.
    muletillas = {"eh", "em", "ehm", "mm", "mmm", "este", "um", "uh"}
    hay = sum(1 for w in words if w["text"].lower().strip(".,;:!?") in muletillas
              or w["text"].rstrip(".,;:!?").endswith("-"))
    if dur > 60 and data.get("motor") != "faster-whisper local" and hay == 0:
        print("   AVISO: la transcripcion no trae ninguna muletilla ni arranque cortado. Revisa en la "
              "documentacion de AssemblyAI que el modelo los conserve antes de cortar.")


if __name__ == "__main__":
    main()
