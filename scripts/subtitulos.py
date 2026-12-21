"""Subtitulos en SRT a partir de los tiempos de palabra del render.

Se generan del ASR del archivo YA MONTADO, nunca de la transcripcion del crudo.
No es un detalle: el crudo tiene otro reloj y un corte saltea palabras, asi que
los tiempos del crudo caen corridos sobre el render. `verify_frases.py --guardar`
deja justo ese archivo, el del render, que es el que entra aquí.

Los cortes de linea no se hacen por cantidad de palabras solamente: se cierra en
la puntuacion y en las pausas del audio. Sin eso los carteles parten las frases
por la mitad ("...no arregla, sino que agranda lo que" / "ya tienes") y el remate
se pierde.

Los unicos arreglos son de TEXTO, nunca de audio: se saca una palabra repetida
seguida, que en un cartel se lee como error de tipeo aunque este en el audio, y
se devuelve al final de su frase un "obviamente" que el ASR puso abriendo la
siguiente por caer justo en un empalme.

Uso:  python scripts/subtitulos.py work/reel/words-reel.json output/reel/reel.srt
"""
import json
import sys

MAX_PAL, MAX_DUR, MAX_CAR, MIN_PAL, PAUSA = 7, 2.6, 44, 2, 0.55

w = [dict(x) for x in json.load(open(sys.argv[1], encoding="utf-8"))]
for i in range(len(w) - 1):
    if (w[i]["text"].lower().strip(" ,.") == w[i + 1]["text"].lower().strip(" ,.")
            and w[i]["text"].lower().strip(" ,.") in ("con", "que", "de", "la", "el")):
        w[i]["borrar"] = True
w = [x for x in w if not x.get("borrar")]
for i, x in enumerate(w):
    if x["text"].strip(" ,.").lower() == "obviamente" and i and w[i - 1]["text"].rstrip().endswith("."):
        w[i - 1]["text"] = w[i - 1]["text"].rstrip()[:-1] + ","
        x["text"] = "obviamente."
        x["pegar"] = True

cues, act = [], []
def cierra():
    if act:
        cues.append({"ini": act[0]["start"], "fin": act[-1]["end"],
                     "texto": " ".join(x["text"] for x in act)})
        act.clear()

for x in w:
    largo = len(" ".join(y["text"] for y in act))
    if act and not x.get("pegar") and (
            len(act) >= MAX_PAL or x["end"] - act[0]["start"] > MAX_DUR
            or largo + 1 + len(x["text"]) > MAX_CAR
            or x["start"] - act[-1]["end"] > PAUSA):
        cierra()
    act.append(x)
    t = x["text"].rstrip()
    if t.endswith((".", "?", "!")) or (t.endswith(",") and len(act) >= MIN_PAL):
        cierra()
cierra()

for i, c in enumerate(cues):                 # mayuscula despues de punto
    if i == 0 or cues[i - 1]["texto"].rstrip().endswith((".", "?", "!")):
        c["texto"] = c["texto"][0].upper() + c["texto"][1:]

def ts(s):
    return f"{int(s//3600):02d}:{int(s%3600//60):02d}:{s%60:06.3f}".replace(".", ",")

open(sys.argv[2], "w", encoding="utf-8").write(
    "\n".join(f"{i}\n{ts(c['ini'])} --> {ts(c['fin'])}\n{c['texto']}\n"
              for i, c in enumerate(cues, 1)))
print(f"{len(cues)} subtitulos -> {sys.argv[2]}")
for c in cues:
    print(f"   {c['ini']:6.2f}-{c['fin']:6.2f}  {c['texto']}")
