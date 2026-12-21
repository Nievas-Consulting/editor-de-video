"""Imprime la transcripcion de un crudo frase por frase, con el segundo en que empieza.

Una frase termina en . ? ! o en una pausa de mas de 0,9 s. Sirve para leer las tomas y
escribir el guion-final.txt con lo que realmente dijo (la ultima toma completa de cada
linea).

Uso: python scripts/frases_crudo.py work/lote-0928/Lunes   (la carpeta con words.json)
"""
import json
import sys
from pathlib import Path

D = Path(sys.argv[1])
w = json.load(open(D / "words.json", encoding="utf-8"))
fr, cur = [], []
for i, x in enumerate(w):
    if cur and x["start"] - cur[-1]["end"] > 0.9:
        fr.append(cur)
        cur = []
    cur.append(x)
    if x["text"].rstrip().endswith((".", "?", "!")):
        fr.append(cur)
        cur = []
if cur:
    fr.append(cur)
for f in fr:
    print(f"{f[0]['start']:7.1f}  {' '.join(x['text'] for x in f)}")
