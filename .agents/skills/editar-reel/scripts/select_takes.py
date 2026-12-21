"""Elige la MEJOR TOMA de cada linea del guion. No corta por silencio.

Para cada linea busca, dentro de la transcripcion, el tramo de palabras
contiguas que mejor la representa.

Como esta resuelto cada requisito
----------------------------------

**Alineacion semi-global, no busqueda por ventanas.**
El guion se alinea ENTERO (gaps penalizados en el guion) contra un tramo
LIBRE de la transcripcion (gaps gratis en los extremos de la transcripcion).
Programacion dinamica, O(n*m).
Esto es lo que impide que "media frase que calza bien" gane: la mitad que
falta se paga como hueco. Una ventana deslizante con score normalizado no
tiene esa propiedad: por eso no se usa.

**Nombres propios escritos distinto.**
Los tokens no se comparan por igualdad sino por similitud de caracteres
(`SequenceMatcher`), y esa similitud entra al score con
`2*sim - MISMATCH_BIAS`, que es una funcion continua: "Antropic" vs
"Anthropic" (sim 0.94) suma casi lo mismo que un acierto exacto, y "cloud"
vs "Claude" (sim 0.73) suma bastante.
Esto es exactamente lo que evita que al algoritmo le convenga dejar afuera
la ultima palabra de la frase: incluir una palabra parecida siempre paga
mas que el hueco de omitirla (GAP), asi que el alineamiento nunca trunca el
final por una letra de diferencia.

**Empate -> toma mas tardia.** El maximo se busca con `>=` recorriendo de
izquierda a derecha, y el backtrack prefiere el camino mas tardio. Con dos
tomas de score identico gana siempre la ultima.

**Orden monotonico.** La linea i se busca a partir de donde termino la
linea i-1. Nunca vuelve a un intento fallido del principio.

**Colchon.** PRE_ROLL antes de la primera palabra y POST_ROLL despues de la
ultima. Cuando dos tomas quedan pegadas, el recorte se negocia en el hueco
entre ambas y **nunca** puede quedar antes del fin de la ultima palabra ni
despues del inicio de la primera de la siguiente.

**Si una linea no aparece, frena.** Sin plan parcial.

Uso:  python scripts/select_takes.py [--guion work/guion-final.txt]
Sale: work/plan_corte.json
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

from common import WORK, die, fmt_ts, read_json, write_json

WORDS = WORK / "transcript" / "words.json"
GUION = WORK / "guion-final.txt"
OUT = WORK / "plan_corte.json"

# --- Parametros de alineacion ---
MISMATCH_BIAS = 0.8   # score de un par = 2*sim - BIAS  (sim=1 -> +1.2 ; sim=0 -> -0.8)
GAP = -0.75           # costo de omitir una palabra (del guion o del tramo)
PERFECT = 2.0 - MISMATCH_BIAS

# --- Umbrales de aceptacion (exigentes a proposito) ---
MIN_SCORE = 0.70      # score normalizado minimo
MIN_COBERTURA = 0.80  # fraccion de palabras del guion realmente encontradas
MIN_RATIO_LARGO = 0.60  # el tramo no puede ser mucho mas corto que la linea
MIN_TOKENS = 3
SIM_ACIERTO = 0.60    # a partir de aquí dos palabras cuentan como "la misma"

# --- Colchon ---
PRE_ROLL = 0.14
POST_ROLL = 0.28

# Hasta aquí dos tomas pegadas se fusionan en un solo segmento (ver
# resolver_solapes). Tiene que ser holgadamente mayor que PRE_ROLL + POST_ROLL
# (0.42 s) (para que una respiracion normal siga fusionando) y bastante menor
# que el silencio que deja una toma fallida entre medio.
MAX_HUECO_FUSION = 0.90


def normalizar(texto: str) -> str:
    t = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def tokenizar(texto: str) -> list[str]:
    return re.findall(r"[a-z0-9ñ]+", normalizar(texto))


_cache: dict[tuple[str, str], float] = {}


def sim(a: str, b: str) -> float:
    """Similitud de caracteres entre dos palabras. Cacheada: se repiten mucho."""
    if a == b:
        return 1.0
    k = (a, b) if a < b else (b, a)
    if k not in _cache:
        _cache[k] = SequenceMatcher(None, k[0], k[1]).ratio()
    return _cache[k]


def puntaje(a: str, b: str) -> float:
    return 2.0 * sim(a, b) - MISMATCH_BIAS


def alinear(guion: list[str], trans: list[str]) -> tuple[float, int, int, int]:
    """Alineacion semi-global: guion completo contra el mejor tramo de trans.

    Devuelve (score_crudo, ini, fin_exclusivo, aciertos).
    Gaps gratis solo en los extremos de `trans`: el guion se alinea entero.
    """
    n, m = len(guion), len(trans)
    if n == 0 or m == 0:
        return (float("-inf"), 0, 0, 0)

    NEG = float("-inf")
    # dp[i][j] = mejor score alineando guion[:i] terminando en trans[:j]
    dp = [[NEG] * (m + 1) for _ in range(n + 1)]
    bt = [[0] * (m + 1) for _ in range(n + 1)]  # 0=diag 1=arriba(gap guion) 2=izq(gap trans)

    for j in range(m + 1):
        dp[0][j] = 0.0          # empezar en cualquier punto de trans: gratis
    for i in range(1, n + 1):
        dp[i][0] = dp[i - 1][0] + GAP
        bt[i][0] = 1

    for i in range(1, n + 1):
        gi = guion[i - 1]
        fila, prev = dp[i], dp[i - 1]
        for j in range(1, m + 1):
            d = prev[j - 1] + puntaje(gi, trans[j - 1])
            u = prev[j] + GAP       # palabra del guion que no esta en el tramo
            l = fila[j - 1] + GAP   # palabra del tramo que no esta en el guion
            # >= en los dos comparadores: ante empate se prefiere el camino
            # que consume mas transcripcion, o sea el mas tardio.
            best, op = d, 0
            if u > best:
                best, op = u, 1
            if l >= best:
                best, op = l, 2
            fila[j] = best
            bt[i][j] = op

    # Fin del tramo: el j mas tardio con score maximo (>= a proposito).
    fin, mejor = 0, NEG
    for j in range(m + 1):
        if dp[n][j] >= mejor:
            mejor, fin = dp[n][j], j

    # Backtrack hasta i == 0 para saber donde arranca el tramo.
    i, j, aciertos = n, fin, 0
    while i > 0:
        op = bt[i][j]
        if op == 0:
            if sim(guion[i - 1], trans[j - 1]) >= SIM_ACIERTO:
                aciertos += 1
            i, j = i - 1, j - 1
        elif op == 1:
            i -= 1
        else:
            j -= 1
    return (mejor, j, fin, aciertos)


def leer_guion(path: Path) -> list[str]:
    lineas = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if s and not s.startswith("#"):
            lineas.append(s)
    if not lineas:
        die(f"{path} no tiene ninguna linea de guion.")
    return lineas


def resolver_solapes(tomas: list[dict]) -> list[dict]:
    """Negocia el colchon entre tomas pegadas y fusiona las contiguas.

    Reglas duras:
      - el fin de una toma NUNCA queda antes del fin de su ultima palabra
      - el inicio de una toma NUNCA queda despues del inicio de su primera palabra
    Si dos tomas son contiguas en el original **y se dicen uno atras del otro**,
    se fusionan en un solo segmento: asi no hay corte en el medio y es imposible
    que se repita audio.

    "Contiguas" es adyacencia de indice de palabra, que NO implica adyacencia en
    el tiempo: entre la ultima palabra de una y la primera de la otra puede haber
    cualquier silencio. Fusionar con un hueco grande mete adentro del entregable
    todo ese tramo (normalmente tomas falladas que el ASR no transcribio) y
    despues `refine_takes` tiene que sacarlo, con riesgo de llevarse texto bueno.
    Paso de verdad en 0815(1).mp4: 8.59 s entre la linea 25 y el CTA, y el
    refinado termino cortando la cabeza del CTA.

    Por eso la fusion pide ademas hueco <= MAX_HUECO_FUSION. Con mas hueco hay
    silencio real donde cortar, y cortar ahi no puede repetir audio: las palabras
    son distintas y estan separadas.
    """
    avisos = []
    for a, b in zip(tomas, tomas[1:]):
        hueco = b["primera_palabra_start"] - a["ultima_palabra_end"]
        if b["ini_idx"] == a["fin_idx"] + 1 and hueco <= MAX_HUECO_FUSION:
            a["fusionar_con_siguiente"] = True
            avisos.append({
                "tipo": "contiguas",
                "entre": [a["linea"], b["linea"]],
                "gap_s": round(hueco, 3),
                "resuelto": "un solo segmento continuo, sin corte en el medio",
            })
            continue

        if a["fin"] <= b["ini"]:
            continue  # no se pisan

        # Se pisan los colchones: se parte el hueco real por el medio.
        piso = a["ultima_palabra_end"]      # no se puede cortar antes de esto
        techo = b["primera_palabra_start"]  # no se puede arrancar despues de esto
        medio = (piso + techo) / 2.0
        a["fin"] = round(max(piso, min(a["fin"], medio)), 3)
        b["ini"] = round(min(techo, max(b["ini"], medio)), 3)
        avisos.append({
            "tipo": "colchon_solapado",
            "entre": [a["linea"], b["linea"]],
            "hueco_s": round(techo - piso, 3),
            "resuelto": f"corte movido a {a['fin']:.3f}s / {b['ini']:.3f}s "
                        f"(entre el fin de una palabra y el inicio de la otra)",
        })
    return avisos


def construir_segmentos(tomas: list[dict]) -> list[dict]:
    """Fusiona las tomas marcadas como contiguas en segmentos de corte."""
    segs: list[dict] = []
    actual = None
    for t in tomas:
        if actual is None:
            actual = {"ini": t["ini"], "fin": t["fin"], "lineas": [t["linea"]]}
        else:
            actual["fin"] = t["fin"]
            actual["lineas"].append(t["linea"])
        if not t.get("fusionar_con_siguiente"):
            segs.append(actual)
            actual = None
        # si se fusiona, la proxima vuelta extiende `actual`
    if actual:
        segs.append(actual)

    offset = 0.0
    for i, s in enumerate(segs, 1):
        s["n"] = i
        s["duracion"] = round(s["fin"] - s["ini"], 3)
        s["nuevo_ini"] = round(offset, 3)
        offset += s["duracion"]
        s["nuevo_fin"] = round(offset, 3)
    return segs


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--guion", default=str(GUION))
    ap.add_argument("--min-score", type=float, default=MIN_SCORE)
    args = ap.parse_args()

    if not WORDS.exists():
        die(f"No existe {WORDS}. Corre antes: python scripts/transcribe.py")
    words = read_json(WORDS)
    trans_tok = [tokenizar(w["text"]) for w in words]
    # Una palabra de la transcripcion puede tokenizarse en 0 o 2 piezas;
    # se aplana manteniendo el indice a la palabra con timestamp original.
    plano, idx_palabra = [], []
    for i, toks in enumerate(trans_tok):
        for t in toks:
            plano.append(t)
            idx_palabra.append(i)

    lineas = leer_guion(Path(args.guion))
    print(f"Guion: {len(lineas)} lineas · Transcripcion: {len(words)} palabras\n")

    tomas, fallos, cursor = [], [], 0
    for n, linea in enumerate(lineas, 1):
        g = tokenizar(linea)
        crudo, ini_rel, fin_rel, aciertos = alinear(g, plano[cursor:])
        ini_p, fin_p = cursor + ini_rel, cursor + fin_rel  # en tokens planos

        score = crudo / (len(g) * PERFECT) if g else 0.0
        cobertura = aciertos / len(g) if g else 0.0
        largo = (fin_p - ini_p) / len(g) if g else 0.0

        problemas = []
        if score < args.min_score:
            problemas.append(f"score {score:.3f} < {args.min_score}")
        if cobertura < MIN_COBERTURA:
            problemas.append(f"cobertura {cobertura:.0%} < {MIN_COBERTURA:.0%}")
        if largo < MIN_RATIO_LARGO:
            problemas.append(f"tramo {largo:.0%} del largo de la linea < {MIN_RATIO_LARGO:.0%}")
        if (fin_p - ini_p) < MIN_TOKENS:
            problemas.append(f"tramo de {fin_p - ini_p} palabras < {MIN_TOKENS}")

        wi, wf = idx_palabra[ini_p], idx_palabra[fin_p - 1] if fin_p > ini_p else idx_palabra[ini_p]
        toma = {
            "linea": n,
            "texto_guion": linea,
            "score": round(score, 4),
            "cobertura": round(cobertura, 4),
            "ratio_largo": round(largo, 4),
            "palabras": fin_p - ini_p,
            "ini_idx": wi,
            "fin_idx": wf,
            "primera_palabra_start": words[wi]["start"],
            "ultima_palabra_end": words[wf]["end"],
            "texto_encontrado": " ".join(w["text"] for w in words[wi:wf + 1]),
            "ini": round(max(0.0, words[wi]["start"] - PRE_ROLL), 3),
            "fin": round(words[wf]["end"] + POST_ROLL, 3),
        }
        estado = "OK " if not problemas else "NO "
        print(f"[{estado}] linea {n:>2}  score {score:.3f}  cobertura {cobertura:>4.0%}  "
              f"{fmt_ts(toma['primera_palabra_start'])} → {fmt_ts(toma['ultima_palabra_end'])}")
        print(f"          guion : {linea[:96]}")
        print(f"          video : {toma['texto_encontrado'][:96]}")
        if problemas:
            print(f"          FALLA : {'; '.join(problemas)}")
            fallos.append({"linea": n, "texto": linea, "problemas": problemas,
                           "score": round(score, 4)})
        print()
        tomas.append(toma)
        cursor = fin_p  # monotonico: la proxima linea busca despues de esta

    if fallos:
        print("=" * 70)
        print(f"FRENO: {len(fallos)} linea(s) del guion no aparecen en el video "
              f"con la exigencia pedida.")
        for f in fallos:
            print(f"  - linea {f['linea']}: {'; '.join(f['problemas'])}")
            print(f"    {f['texto']}")
        print("No se escribe plan de corte. Corrige el guion o baja --min-score "
              "sabiendo lo que estás aflojando.")
        sys.exit(2)

    avisos = resolver_solapes(tomas)
    segmentos = construir_segmentos(tomas)

    dur_original = round(max(w["end"] for w in words), 3)
    dur_final = round(sum(s["duracion"] for s in segmentos), 3)
    plan = {
        "resumen": {
            "lineas": len(lineas),
            "segmentos": len(segmentos),
            "duracion_original_s": dur_original,
            "duracion_final_s": dur_final,
            "recortado_s": round(dur_original - dur_final, 3),
            "score_min": round(min(t["score"] for t in tomas), 4),
            "score_promedio": round(sum(t["score"] for t in tomas) / len(tomas), 4),
            "pre_roll_s": PRE_ROLL,
            "post_roll_s": POST_ROLL,
        },
        "avisos": avisos,
        "tomas": tomas,
        "segmentos": segmentos,
    }
    write_json(OUT, plan)

    print("=" * 70)
    print(f"{len(segmentos)} segmentos · {dur_final:.1f}s finales "
          f"(de {dur_original:.1f}s) · score min {plan['resumen']['score_min']:.3f}")
    if avisos:
        print(f"\n{len(avisos)} aviso(s) de tomas pegadas:")
        for a in avisos:
            print(f"  - lineas {a['entre'][0]}→{a['entre'][1]} [{a['tipo']}]: {a['resuelto']}")
    print(f"\n-> {OUT}")


if __name__ == "__main__":
    main()
