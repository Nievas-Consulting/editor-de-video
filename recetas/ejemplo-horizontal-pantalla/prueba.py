"""Deja la receta lista para correr SIN grabar nada: escribe words.json con tiempos inventados a
partir del guion de ejemplo y crudo/camara.mp4 con una imagen de prueba y un tono.

Cuando tengas tu grabación: pon el corte en crudo/camara.mp4 (o indica otra ruta con la variable
de entorno RECETA_CAMARA) y corre transcribir.py, que pisa words.json con los tiempos reales.

Uso: python prueba.py
"""
import json
import subprocess
from pathlib import Path

AQUI = Path(__file__).parent

# El guion de ejemplo. Si lo cambias, cambia también las frases de planos.json y acciones.json.
GUION = ("Hoy te muestro cómo se ve por dentro el panel de un negocio. "
         "Arriba están los pedidos de hoy, que se cuentan solos. "
         "Al lado, cuántos se respondieron a tiempo. "
         "Abajo, los últimos clientes, con sus datos difuminados. "
         "Y con un clic se envía el resumen del día. "
         "Así de simple. Si te sirve, suscríbete para ver el próximo.")


def main():
    w, t = [], 0.4
    for p in GUION.split():
        d = 0.10 + 0.045 * len(p)
        w.append({"text": p, "start": round(t, 3), "end": round(t + d, 3)})
        t += d + (0.32 if p[-1] in ".," else 0.05)
    dur = t + 0.5
    json.dump(w, open(AQUI / "words.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    (AQUI / "crudo").mkdir(exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=1920x1080:r=30:d={dur:.2f}",
                    "-f", "lavfi", "-i", f"sine=f=200:d={dur:.2f}", "-shortest", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", str(AQUI / "crudo" / "camara.mp4")], check=True)
    print(f"{len(w)} palabras, {dur:.2f} s -> words.json y crudo/camara.mp4")


if __name__ == "__main__":
    main()
