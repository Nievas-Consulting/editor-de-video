"""Imprime la transcripcion en bloques separados por pausas. Solo para leer."""
import json, sys
from pathlib import Path

ruta = Path(sys.argv[1])
pausa = float(sys.argv[2]) if len(sys.argv) > 2 else 0.6
w = json.loads(ruta.read_text(encoding="utf-8"))
out, cur = [], []
for x in w:
    if cur and x["start"] - cur[-1]["end"] >= pausa:
        out.append(cur); cur = []
    cur.append(x)
if cur:
    out.append(cur)
for b in out:
    print(f"[{b[0]['start']:7.2f}-{b[-1]['end']:7.2f}] " + " ".join(t["text"] for t in b))
