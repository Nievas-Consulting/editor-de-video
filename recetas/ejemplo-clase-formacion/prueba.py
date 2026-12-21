"""Deja la receta lista para correr SIN grabar nada: escribe words_crudo.json con tiempos
inventados a partir del guion de ejemplo (con una toma en falso adentro, para que el corte tenga
algo que sacar) y crudo/clase.mp4 con una imagen de prueba y un tono.

Cuando tengas tu grabación: ponla en crudo/clase.mp4 (o indica otra ruta con RECETA_CRUDO),
transcríbela con transcribir.py y arma tramos.json leyendo words_crudo.json.

Uso: python prueba.py
"""
import json
import subprocess
from pathlib import Path

AQUI = Path(__file__).parent

# "En esta clase vas a... perdón." es la toma en falso: tramos.json la deja afuera.
GUION = ("Bienvenido a la primera clase del curso. "
         "En esta clase vas a... perdón. "
         "En esta clase vas a ver tres cosas: qué es un proceso, cómo se documenta y por dónde empezar. "
         "Un proceso es una serie de pasos que se repiten siempre igual. "
         "Por ejemplo: llega un pedido, se prepara y se envía. "
         "Para documentarlo anotas quién lo hace, con qué herramienta y cuánto tarda. "
         "¿Y por dónde empezar? Por el proceso que más se repite en tu semana. "
         "Nos vemos en la próxima clase.")


def main():
    w, t = [], 0.6
    for p in GUION.split():
        d = 0.10 + 0.045 * len(p)
        w.append({"text": p, "start": round(t, 3), "end": round(t + d, 3)})
        t += d + (0.45 if p[-1] in ".?" else 0.30 if p[-1] in ",:" else 0.06)
    dur = t + 0.6
    json.dump(w, open(AQUI / "words_crudo.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    (AQUI / "crudo").mkdir(exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=1920x1080:r=30:d={dur:.2f}",
                    "-f", "lavfi", "-i", f"sine=f=200:d={dur:.2f}", "-shortest", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", str(AQUI / "crudo" / "clase.mp4")], check=True)
    print(f"{len(w)} palabras, {dur:.2f} s -> words_crudo.json y crudo/clase.mp4")


if __name__ == "__main__":
    main()
