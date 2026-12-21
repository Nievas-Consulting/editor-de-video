"""Agrupa la transcripcion en bloques separados por pausas y marca las repeticiones.

Dos cosas a la vez:

1. Bloques: se corta un bloque cuando el silencio entre dos palabras supera
   --pausa (default 0.45 s). Cada bloque trae inicio, fin, duracion y el
   silencio que lo separa del bloque anterior.

2. Repeticiones: cuando dos bloques cercanos dicen casi lo mismo, es la misma
   frase grabada de nuevo. Se agrupan en un "cluster de intentos" y se informa
   el silencio entre intento y intento: que es justo el respiro que se toma
   uno antes de repetir, y la pista mas confiable para saber donde cortar.

Uso:  python scripts/group_by_pauses.py [--pausa 0.45] [--sim 0.55] [--ventana 4]
Sale: work/transcript/bloques.json
      docs/transcripcion_bloques.md
"""
from __future__ import annotations

import argparse
import re
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

from common import DOCS, WORK, die, fmt_ts, read_json, write_json

WORDS = WORK / "transcript" / "words.json"
OUT_JSON = WORK / "transcript" / "bloques.json"
OUT_MD = DOCS / "transcripcion_bloques.md"

# Muletillas: no cuentan para decidir si dos bloques dicen lo mismo.
MULETILLAS = {"eh", "em", "este", "o", "sea", "digamos", "bueno", "ehm", "mmm",
              "ah", "aa", "mm", "uh", "hm"}


def normalizar(texto: str) -> list[str]:
    """Minusculas, sin tildes ni puntuacion -> lista de palabras."""
    t = unicodedata.normalize("NFD", texto.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.findall(r"[a-z0-9ñ]+", t)


def sin_muletillas(palabras: list[str]) -> list[str]:
    return [p for p in palabras if p not in MULETILLAS] or palabras


def agrupar(words: list[dict], pausa: float) -> list[dict]:
    bloques: list[dict] = []
    actual: list[dict] = []
    for i, w in enumerate(words):
        if actual:
            gap = w["start"] - actual[-1]["end"]
            if gap >= pausa:
                bloques.append(cerrar(actual, len(bloques)))
                actual = []
        actual.append(w)
    if actual:
        bloques.append(cerrar(actual, len(bloques)))

    for i, b in enumerate(bloques):
        b["silencio_previo"] = round(b["start"] - bloques[i - 1]["end"], 3) if i else round(b["start"], 3)
    return bloques


def cerrar(palabras: list[dict], idx: int) -> dict:
    texto = " ".join(w["text"] for w in palabras)
    return {
        "n": idx + 1,
        "start": round(palabras[0]["start"], 3),
        "end": round(palabras[-1]["end"], 3),
        "duracion": round(palabras[-1]["end"] - palabras[0]["start"], 3),
        "palabras": len(palabras),
        "texto": texto,
        "_norm": sin_muletillas(normalizar(texto)),
    }


def similitud(a: list[str], b: list[str]) -> float:
    if not a or not b:
        return 0.0
    return SequenceMatcher(None, a, b).ratio()


def prefijo_comun(a: list[str], b: list[str]) -> int:
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def detectar_repeticiones(bloques: list[dict], sim: float, ventana: int) -> list[dict]:
    """Une bloques cercanos que dicen casi lo mismo en clusters de intentos."""
    cluster_de: dict[int, int] = {}
    clusters: list[list[int]] = []

    for i, b in enumerate(bloques):
        for j in range(i + 1, min(i + 1 + ventana, len(bloques))):
            o = bloques[j]
            ratio = similitud(b["_norm"], o["_norm"])
            pref = prefijo_comun(b["_norm"], o["_norm"])
            # Prefijo largo = arranco la frase igual y se cortó a mitad.
            es_rep = ratio >= sim or (pref >= 3 and min(len(b["_norm"]), len(o["_norm"])) >= 3)
            if not es_rep:
                continue
            ci, cj = cluster_de.get(i), cluster_de.get(j)
            if ci is None and cj is None:
                clusters.append([i, j])
                cluster_de[i] = cluster_de[j] = len(clusters) - 1
            elif ci is None:
                clusters[cj].append(i); cluster_de[i] = cj
            elif cj is None:
                clusters[ci].append(j); cluster_de[j] = ci
            elif ci != cj:
                for k in clusters[cj]:
                    cluster_de[k] = ci
                clusters[ci].extend(clusters[cj])
                clusters[cj] = []

    salida = []
    for idxs in clusters:
        if len(idxs) < 2:
            continue
        idxs = sorted(set(idxs))
        intentos = []
        for pos, i in enumerate(idxs):
            b = bloques[i]
            silencio = round(b["start"] - bloques[idxs[pos - 1]]["end"], 3) if pos else None
            intentos.append({
                "bloque": b["n"], "start": b["start"], "end": b["end"],
                "duracion": b["duracion"], "texto": b["texto"],
                "silencio_desde_intento_anterior": silencio,
                "palabras": b["palabras"],
            })
        # La toma mas larga suele ser la completa; se sugiere, no se impone.
        mejor = max(intentos, key=lambda x: (x["palabras"], x["duracion"]))
        salida.append({
            "intentos": len(intentos),
            "start": intentos[0]["start"],
            "end": intentos[-1]["end"],
            "tomas": intentos,
            "toma_sugerida": mejor["bloque"],
            "descartable_s": round(sum(t["duracion"] for t in intentos) - mejor["duracion"], 3),
        })
    salida.sort(key=lambda c: c["start"])
    for i, c in enumerate(salida, 1):
        c["cluster"] = i
    return salida


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pausa", type=float, default=0.45, help="silencio minimo que corta bloque (s)")
    ap.add_argument("--sim", type=float, default=0.55, help="similitud minima para considerar repeticion")
    ap.add_argument("--ventana", type=int, default=4, help="cuantos bloques adelante comparar")
    args = ap.parse_args()

    if not WORDS.exists():
        die(f"No existe {WORDS}. Corre antes: python scripts/transcribe.py")
    words = read_json(WORDS)

    bloques = agrupar(words, args.pausa)
    clusters = detectar_repeticiones(bloques, args.sim, args.ventana)
    en_cluster = {t["bloque"] for c in clusters for t in c["tomas"]}
    for b in bloques:
        b["repetido"] = b["n"] in en_cluster
        b.pop("_norm", None)

    resumen = {
        "umbral_pausa_s": args.pausa,
        "umbral_similitud": args.sim,
        "bloques": len(bloques),
        "palabras": len(words),
        "duracion_s": round(words[-1]["end"], 3) if words else 0,
        "clusters_repeticion": len(clusters),
        "bloques_repetidos": len(en_cluster),
        "segundos_descartables": round(sum(c["descartable_s"] for c in clusters), 3),
    }
    write_json(OUT_JSON, {"resumen": resumen, "bloques": bloques, "repeticiones": clusters})

    # --- Markdown legible ---
    L = ["# Transcripción agrupada por pausas", "",
         f"- Fuente: `work/transcript/words.json` (AssemblyAI, es, disfluencies=on)",
         f"- {resumen['palabras']} palabras · {resumen['bloques']} bloques · "
         f"{resumen['duracion_s']:.1f} s de habla",
         f"- Corte de bloque: silencio ≥ **{args.pausa} s**",
         f"- Clusters con repetición: **{resumen['clusters_repeticion']}** "
         f"({resumen['bloques_repetidos']} bloques) · "
         f"descartables ≈ **{resumen['segundos_descartables']:.1f} s`**".replace("`", ""),
         "", "## Bloques", "",
         "| # | inicio | fin | dur | silencio previo | texto |",
         "|---|--------|-----|-----|-----------------|-------|"]
    for b in bloques:
        marca = " 🔁" if b["repetido"] else ""
        L.append(f"| {b['n']}{marca} | {fmt_ts(b['start'])} | {fmt_ts(b['end'])} | "
                 f"{b['duracion']:.2f}s | {b['silencio_previo']:.2f}s | {b['texto']} |")

    L += ["", "## Repeticiones (intentos de la misma frase)", ""]
    if not clusters:
        L.append("_No se detectaron repeticiones con los umbrales actuales._")
    for c in clusters:
        L += [f"### Cluster {c['cluster']}: {c['intentos']} intentos "
              f"({fmt_ts(c['start'])} → {fmt_ts(c['end'])})", "",
              "| intento | bloque | inicio | fin | dur | silencio desde el intento anterior | texto |",
              "|---------|--------|--------|-----|-----|-----------------------------------|-------|"]
        for k, t in enumerate(c["tomas"], 1):
            sil = "-" if t["silencio_desde_intento_anterior"] is None else \
                  f"**{t['silencio_desde_intento_anterior']:.2f}s**"
            estrella = " ⭐" if t["bloque"] == c["toma_sugerida"] else ""
            L.append(f"| {k}{estrella} | {t['bloque']} | {fmt_ts(t['start'])} | {fmt_ts(t['end'])} | "
                     f"{t['duracion']:.2f}s | {sil} | {t['texto']} |")
        L += ["", f"Toma sugerida: bloque **{c['toma_sugerida']}** "
                  f"(la más completa) · se descartan ≈ {c['descartable_s']:.2f}s", ""]

    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text("\n".join(L), encoding="utf-8")

    print(f"{resumen['bloques']} bloques · {resumen['clusters_repeticion']} clusters de repeticion "
          f"· {resumen['segundos_descartables']:.1f}s descartables")
    print(f"-> {OUT_JSON}")
    print(f"-> {OUT_MD}")


if __name__ == "__main__":
    main()
