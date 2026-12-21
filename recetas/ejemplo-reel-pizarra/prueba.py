"""Deja la receta lista para correr SIN grabar nada: escribe words_<parte>.json con tiempos
inventados a partir del guion de ejemplo y crudo/<parte>.mp4 con una imagen de prueba y un tono.

Sirve para ver el pizarrón y el armado funcionando antes de tener tu crudo. Cuando lo tengas,
reemplaza los crudo/*.mp4 por tus cortes y corre transcribir.py: los words_*.json se pisan con
los tiempos reales.

Uso: python prueba.py
"""
import json
import subprocess
from pathlib import Path

AQUI = Path(__file__).parent

# El guion de ejemplo. Si lo cambias, cambia también las frases de armar_spec.py.
GUION = {
    "hook1": "Así se ordena la atención de un negocio en un solo pizarrón.",
    "hook2": "Si respondes tarde, el cliente le compra a otro.",
    "cuerpo": ("Todo empieza en tus canales, el teléfono y los mensajes. "
               "El primer equipo responde cada consulta al momento. "
               "Por ejemplo, alguien pregunta si tienen stock y recibe la respuesta en segundos. "
               "El segundo equipo hace el seguimiento de los que no compraron. "
               "El que dijo lo pienso no se enfría: vuelve como cliente. "
               "Arriba, un supervisor te avisa solo lo que necesita de ti. "
               "Y abajo, una sola memoria que comparten todos. "
               "Si quieres el esquema completo, comenta PIZARRA."),
}


def palabras(texto):
    out, t = [], 0.25
    for p in texto.split():
        d = 0.10 + 0.045 * len(p)
        out.append({"text": p, "start": round(t, 3), "end": round(t + d, 3)})
        t += d + (0.30 if p[-1] in ".,:" else 0.05)
    return out, t + 0.3


def main():
    (AQUI / "crudo").mkdir(exist_ok=True)
    for parte, texto in GUION.items():
        w, dur = palabras(texto)
        json.dump(w, open(AQUI / f"words_{parte}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        salida = AQUI / "crudo" / f"{parte}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=1920x1080:r=30:d={dur:.2f}",
                        "-f", "lavfi", "-i", f"sine=f=180:d={dur:.2f}", "-shortest", "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", str(salida)], check=True)
        print(f"{parte}: {len(w)} palabras, {dur:.2f} s -> {salida.name}")


if __name__ == "__main__":
    main()
