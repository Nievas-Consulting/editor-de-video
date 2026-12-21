"""Muestra los segmentos del plan de una pieza con las palabras del crudo que caen adentro.

Uso: python scripts/plan_ver.py work/lote-0928/Viernes [desde_s hasta_s]
Sirve para ver donde corta cada segmento cuando el verificador marca una punta comida, un
silencio interno o una traba.
"""
import json
import sys
from pathlib import Path

D = Path(sys.argv[1])
p = json.load(open(D / "plan_corte.json", encoding="utf-8"))
w = json.load(open(D / "words.json", encoding="utf-8"))
a, b = (float(sys.argv[2]), float(sys.argv[3])) if len(sys.argv) > 3 else (0, 1e9)
for s in p["segmentos"]:
    if s["fin"] < a or s["ini"] > b:
        continue
    dentro = [x["text"] for x in w if x["start"] >= s["ini"] - 0.05 and x["end"] <= s["fin"] + 0.05]
    print(f"lineas {s['lineas']}  {s['ini']:.2f}-{s['fin']:.2f}  (nuevo {s.get('nuevo_ini', 0):.2f})  "
          f"{' '.join(dentro)}")
