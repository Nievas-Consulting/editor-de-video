"""La línea de tiempo de la clase, palabra por palabra: resuelve las frases de clase.py sobre
words_corte.json y escribe linea.json (planos, escenas y secciones en segundos del video final,
que empieza con la tarjeta de apertura).

Uso: python linea.py  -> linea.json
"""
import json
import re
import subprocess
import unicodedata
from pathlib import Path

import clase as C

AQUI = Path(__file__).parent
OFF = C.APERTURA_DUR


def norm(s):
    s = unicodedata.normalize("NFD", s.lower())
    return re.sub(r"[^a-z0-9 ]", "", "".join(c for c in s if unicodedata.category(c) != "Mn"))


PAL = json.load(open(AQUI / "words_corte.json", encoding="utf-8"))
TOK = [norm(w["text"]) for w in PAL]


def ancla(frase, despues=-1.0):
    """el segundo (del video final) en que empieza `frase`, buscando desde `despues`"""
    q = norm(frase).split()
    for i in range(len(TOK) - len(q) + 1):
        if PAL[i]["start"] + OFF >= despues and TOK[i:i + len(q)] == q:
            # el cambio va en el aire antes de la palabra, nunca encima
            antes = PAL[i - 1]["end"] if i else 0.0
            return round(OFF + max(antes, PAL[i]["start"] - 0.12), 3), round(OFF + PAL[i]["start"], 3)
    raise SystemExit(f"no encontré {frase!r} después de {despues:.2f} s en words_corte.json")


def main():
    dur_corte = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                               "-of", "csv=p=0", str(AQUI / "corte" / "corte.mp4")]).decode())
    fin = round(OFF + dur_corte, 3)
    planos, t = [{"plano": "A", "ini": 0.0}], -1.0
    for p, frase in C.PLANOS:
        corte, _ = ancla(frase, t)
        planos.append({"plano": p, "ini": corte if planos[1:] else OFF})   # el primero, justo después de la apertura
        t = corte
    for i, p in enumerate(planos):
        p["fin"] = planos[i + 1]["ini"] if i + 1 < len(planos) else fin
    escenas, t = [], -1.0
    for e in C.ESCENAS:
        ini, _ = ancla(e["desde"], t)
        items, ti = [], ini - 0.2
        for txt, frase in e["items"]:
            _, ti = ancla(frase, ti)
            items.append({"txt": txt, "t": ti})
        escenas.append({"id": e["id"], "tipo": e["tipo"], "titulo": e["titulo"], "ini": ini, "items": items})
        t = ini
    for i, e in enumerate(escenas):
        e["fin"] = escenas[i + 1]["ini"] if i + 1 < len(escenas) else fin
    secciones, t = [], -1.0
    for txt, frase in C.SECCIONES:
        ini, _ = ancla(frase, t)
        secciones.append({"txt": txt, "ini": ini})
        t = ini
    for i, s in enumerate(secciones):
        s["fin"] = secciones[i + 1]["ini"] if i + 1 < len(secciones) else fin
    json.dump({"apertura": OFF, "fin": fin, "planos": planos, "escenas": escenas, "secciones": secciones},
              open(AQUI / "linea.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    cara = sum(p["fin"] - p["ini"] for p in planos if p["plano"] in "CL")
    completo = max([p["fin"] - p["ini"] for p in planos if p["plano"] == "P"] or [0])
    print(f"{fin:.2f} s · {len(planos)} planos · {len(escenas)} escenas · cara en pantalla {100 * cara / fin:.0f}% · "
          f"tablero completo más largo {completo:.1f} s")
    for p in planos:
        print(f"  {p['plano']} {p['ini']:6.2f} - {p['fin']:6.2f}")


if __name__ == "__main__":
    main()
