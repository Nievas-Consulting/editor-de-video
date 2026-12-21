"""Transcribe el corte de la cámara (crudo/camara.mp4 o RECETA_CAMARA) a words.json, en local y gratis, con
faster-whisper (pip install faster-whisper). El primer uso baja el modelo (~1,5 GB).

Revisa siempre las palabras que planos.json y acciones.json usan de ancla: si whisper escribe mal una (un nombre
propio, una marca), corrige el texto en el JSON sin tocar los tiempos, o cambia la frase en
planos.json. Si junta varias palabras en un instante, reparte sus tiempos a mano.

Uso: python transcribir.py
     python transcribir.py --archivo video.mp4 --salida verif_words.json
"""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).parent


def palabras(ruta, modelo="large-v3"):
    from faster_whisper import WhisperModel
    m = WhisperModel(modelo, device="cpu", compute_type="int8")
    segs, _ = m.transcribe(str(ruta), language="es", word_timestamps=True, condition_on_previous_text=False)
    return [{"text": x.word.strip(), "start": round(x.start, 3), "end": round(x.end, 3)}
            for s in segs for x in (s.words or []) if x.word.strip()]


if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] == "--archivo":
        w = palabras(args[1])
        json.dump(w, open(args[3], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(args[3], len(w), "palabras")
        sys.exit()
    import os
    camara = os.environ.get("RECETA_CAMARA", AQUI / "crudo" / "camara.mp4")
    w = palabras(camara)
    json.dump(w, open(AQUI / "words.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("words.json", len(w), "palabras")
