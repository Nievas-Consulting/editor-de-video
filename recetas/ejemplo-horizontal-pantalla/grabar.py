"""Graba la página que se muestra en el video, cuadro por cuadro, del largo de la cámara.

Usa scripts/pantalla/grabar_web.mjs (reloj falso, escala fija, difuminado en la página) partido
en tramos paralelos. Las acciones de acciones.json se anclan a frases de words.json: cada clic
cae en su palabra aunque cambie el corte.

La página: la variable de entorno RECETA_URL (tu panel en local, por ejemplo
http://localhost:5173/) o, si no está, la página de prueba del repo.

Uso: python grabar.py [--procesos 3]
Sale: cuadros/c00000.jpg ... (3840x2160, no se versionan)
"""
import argparse
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

AQUI = Path(__file__).parent
RAIZ = AQUI.parents[1]
FPS = 30
CAMARA = Path(os.environ.get("RECETA_CAMARA", AQUI / "crudo" / "camara.mp4"))
URL = os.environ.get("RECETA_URL", str(RAIZ / "scripts" / "pantalla" / "prueba" / "panel.html"))


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z0-9 ]", "", "".join(c for c in s if unicodedata.category(c) != "Mn"))


def buscar(palabras, frase, desde=0):
    tok = [norm(w["text"]) for w in palabras]
    q = norm(frase).split()
    for i in range(desde, len(tok) - len(q) + 1):
        if tok[i:i + len(q)] == q:
            return i
    sys.exit(f"no encontré la frase {frase!r} en words.json")


def duracion(v):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", str(v)]).decode())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--procesos", type=int, default=3)
    a = ap.parse_args()
    palabras = json.load(open(AQUI / "words.json", encoding="utf-8"))
    acciones = []
    for acc in json.load(open(AQUI / "acciones.json", encoding="utf-8")):
        i = buscar(palabras, acc.pop("frase"))
        t = palabras[i]["start"] + acc.pop("despues", 0)
        acciones.append(dict(acc, cuadro=int(round(t * FPS))))
    salida = AQUI / "cuadros"
    salida.mkdir(exist_ok=True)
    (salida / "acciones.json").write_text(json.dumps(acciones, indent=1), encoding="utf-8")
    difu = AQUI / ("difuminar.json" if (AQUI / "difuminar.json").exists() else "difuminar.ejemplo.json")
    lista = salida / "difuminar_lista.json"
    subprocess.run([sys.executable, str(RAIZ / "scripts" / "pantalla" / "difuminar.py"), "textos", str(difu),
                    "-o", str(lista)], check=True)
    n = int(round(duracion(CAMARA) * FPS)) + 2
    print(f"{n} cuadros de {URL} · acciones: {acciones}")
    subprocess.run([sys.executable, str(RAIZ / "scripts" / "pantalla" / "grabar_en_paralelo.py"),
                    "--hasta", str(n), "--tramo", "300", "--procesos", str(a.procesos), "--",
                    "--url", URL, "--dir", str(salida), "--acciones", str(salida / "acciones.json"),
                    "--difuminar", str(lista)], check=True)


if __name__ == "__main__":
    main()
