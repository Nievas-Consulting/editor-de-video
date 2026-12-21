"""Las partes del reel y sus versiones: cada versión lleva su gancho y el cuerpo entero.

Los cortes ya editados (uno por parte) van en crudo/<parte>.mp4, o en la carpeta que indique la
variable de entorno RECETA_CRUDO. Para probar la receta sin grabar nada: python prueba.py.
"""
import json
import os
import subprocess
from pathlib import Path

AQUI = Path(__file__).parent
CORTE = Path(os.environ.get("RECETA_CRUDO", AQUI / "crudo"))
FPS = 30
PARTES = ("hook1", "hook2", "cuerpo")


def ruta(parte):
    return CORTE / f"{parte}.mp4"


def _cuadros(v):
    if not v.exists():
        raise SystemExit(f"falta {v}: pon ahí el corte de esa parte (o corre python prueba.py)")
    r = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0",
                        "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(v)],
                       capture_output=True, text=True, check=True)
    return int(r.stdout.strip())


CUADROS = {p: _cuadros(ruta(p)) for p in PARTES}
# las palabras de cada parte (transcribir.py o prueba.py); las que falten se avisan al usarlas
PAL = {p: json.load(open(AQUI / f"words_{p}.json", encoding="utf-8")) for p in PARTES
       if (AQUI / f"words_{p}.json").exists()}

# Cada versión se ve y se escucha un poco distinta para que la plataforma no las tome como el
# mismo video: otro gancho, otro tamaño de subtítulo y otra velocidad (atempo, sin cambiar el tono).
# La tipografía es la libre del repo (composicion/assets/fonts); cambia "ttf" y "fuente" si sumas otras.
VERSIONES = {
    1: {"hook": "hook1", "fuente": "Bricolage Grotesque", "ttf": "BricolageGrotesque.ttf", "tamano": 64, "vel": 1.00},
    2: {"hook": "hook2", "fuente": "Bricolage Grotesque", "ttf": "BricolageGrotesque.ttf", "tamano": 70, "vel": 1.04},
}
for _v in VERSIONES.values():
    _v["cuerpo"] = [(0, CUADROS["cuerpo"])]
