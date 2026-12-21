"""Corta las piezas de un reel grabado con varios hooks y un cuerpo.

El caso: se graban varios hooks distintos para el mismo video, uno atras de
otro, y despues el cuerpo con su CTA. El material es UN archivo.

Dos modos, y la diferencia es que se entrega:

- `--modo variantes` (por defecto): N videos completos, cada uno el mismo
  cuerpo con la cabeza cambiada. Es el lote 0815.
- `--modo partes`: N+1 videos SUELTOS: cada hook por su cuenta y el cuerpo por
  su cuenta, para montarlos despues. Se pidio asi: "solamente
  cuatro hooks y un solo cuerpo, no cuatro videos con el mismo cuerpo".

En los dos casos se apoya en el plan que ya existe (`select_takes.py` +
`refine_takes.py`): las lineas del guion que son hooks se pasan en `--hooks`,
el resto es cuerpo.

## Por que no se corta el cuerpo una vez y se pega

Seria mas rapido: un corte del cuerpo y N concatenaciones con `-c copy`. Pero
`concat` con copia de streams exige que las dos partes tengan los mismos
parametros de encode hasta el detalle, y cuando no coinciden no falla: entrega
un archivo con el audio corrido o un salto en el primer frame del pegado. Cada
salida se corta de una sola pasada desde el crudo, que es el mismo camino ya
probado de `apply_cut.py`. Cuesta N encodes; a cambio no hay pegado que revisar.

Uso:  python scripts/cut_variants.py --hooks 1,2,3,4 [--fuente input/x.mp4]
                                     [--escalar] [--prefijo reel_hook]
      python scripts/cut_variants.py --hooks 1,2,3,4 --modo partes \
                                     --prefijo leads_ --fuente input/Lunes.mp4 \
                                     --dir lote-0830/1-lunes-leads
Sale: output/reel_hook1.mp4 ...            (modo variantes)
      output/<--dir>/leads_hook1.mp4 ... leads_cuerpo.mp4   (modo partes)
      work/plan_hook1.json ... (el plan de cada salida)
"""
from __future__ import annotations

import argparse
from pathlib import Path

from apply_cut import cortar
from common import OUTPUT, WORK, die, ffprobe, find_source, fmt_ts, read_json, write_json

PLAN = WORK / "plan_corte.json"


def plan_con(plan: dict, quedan: set[int], etiqueta: str) -> dict:
    """Plan de una salida: solo los segmentos cuyas lineas estan todas en `quedan`.

    El control de mezcla es el que sostiene la idea entera: si un segmento junta
    una linea que queda con una que se va, al cortar se lleva puesta la que no
    iba. Frena en vez de entregar un video al que le sobra o le falta una frase.
    """
    segs = [dict(s) for s in plan["segmentos"] if any(n in quedan for n in s["lineas"])]
    for s in segs:
        fuera = [n for n in s["lineas"] if n not in quedan]
        if fuera:
            die(f"[{etiqueta}] El segmento {fmt_ts(s['ini'])}→{fmt_ts(s['fin'])} junta "
                f"líneas que quedan con {fuera}, que no va en esta salida. "
                f"Sepáralas en el guion antes de cortar.")

    t = 0.0
    for i, s in enumerate(segs, 1):
        s["n"] = i
        s["duracion"] = round(s["fin"] - s["ini"], 3)
        s["nuevo_ini"] = round(t, 3)
        t += s["duracion"]
        s["nuevo_fin"] = round(t, 3)

    nuevo = {k: v for k, v in plan.items() if k not in ("segmentos", "resumen")}
    nuevo["segmentos"] = segs
    nuevo["resumen"] = {**plan["resumen"], "parte": etiqueta,
                        "lineas": sorted(quedan),
                        "segmentos": len(segs), "duracion_final_s": round(t, 3)}
    return nuevo


def salidas_de(plan: dict, hooks: list[int],
               modo: str) -> list[tuple[str, str, set[int]]]:
    """(sufijo del mp4, nombre del plan, lineas del guion que quedan)."""
    cuerpo = sorted({n for s in plan["segmentos"] for n in s["lineas"]} - set(hooks))
    if modo == "variantes":
        # El sufijo es solo el numero: `--prefijo reel_hook` + "1" = reel_hook1.
        return [(str(h), f"hook{h}", {h, *cuerpo}) for h in hooks]
    if not cuerpo:
        die("El plan no tiene ninguna línea fuera de los hooks: no hay cuerpo que cortar.")
    return ([(f"hook{h}", f"hook{h}", {h}) for h in hooks]
            + [("cuerpo", "cuerpo", set(cuerpo))])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hooks", required=True,
                    help="líneas del guion que son hooks, ej: 1,2,3,4")
    ap.add_argument("--modo", choices=("variantes", "partes"), default="variantes",
                    help="variantes: N videos hook+cuerpo · partes: cada hook suelto + el cuerpo suelto")
    ap.add_argument("--fuente", default=None)
    ap.add_argument("--prefijo", default="reel_hook")
    ap.add_argument("--dir", default=None,
                    help="subcarpeta de output/ donde dejar las salidas "
                         "(un lote de varias piezas se mezcla si van todas sueltas)")
    ap.add_argument("--escalar", action="store_true",
                    help="escala a la resolución de render de source_info.json")
    ap.add_argument("--preset", default="veryfast")
    ap.add_argument("--crf", default="20")
    args = ap.parse_args()

    if not PLAN.exists():
        die(f"Falta {PLAN}. Corre select_takes.py y refine_takes.py primero.")
    plan = read_json(PLAN)
    hooks = [int(x) for x in args.hooks.split(",") if x.strip()]

    lineas_plan = {n for s in plan["segmentos"] for n in s["lineas"]}
    faltan = [h for h in hooks if h not in lineas_plan]
    if faltan:
        die(f"El plan no tiene segmentos para el/los hook(s) {faltan}.")

    fuente = Path(args.fuente) if args.fuente else find_source()
    escala = None
    if args.escalar:
        d = read_json(WORK / "source_info.json")["decision"]
        escala = (d["render_w"], d["render_h"])

    carpeta = OUTPUT / args.dir if args.dir else OUTPUT
    partes = salidas_de(plan, hooks, args.modo)
    print(f"Fuente    : {fuente.name}")
    print(f"Destino   : {carpeta}")
    print(f"Modo      : {args.modo} · hooks {hooks} · cuerpo: el resto del guion")
    print(f"Salidas   : {len(partes)}")
    if escala:
        print(f"Escala    : {escala[0]}x{escala[1]}")
    print()

    hechas = []
    for sufijo, nombre_plan, quedan in partes:
        etiqueta = nombre_plan
        p = plan_con(plan, quedan, etiqueta)
        write_json(WORK / f"plan_{nombre_plan}.json", p)
        destino = carpeta / f"{args.prefijo}{sufijo}.mp4"
        dur = p["resumen"]["duracion_final_s"]
        print(f"{etiqueta}: {len(p['segmentos'])} segmentos · {dur:.2f}s → {destino.name}")
        cortar(fuente, p["segmentos"], destino, escala, args.preset, args.crf)
        real = float(ffprobe(destino)["format"]["duration"])
        delta = real - dur
        estado = "ok" if abs(delta) <= 0.15 else f"⚠️ difiere {delta:+.2f}s"
        print(f"        -> {destino}  ({real:.2f}s real, {estado})\n")
        hechas.append((etiqueta, destino, real))

    print("=" * 70)
    for etiqueta, d, real in hechas:
        print(f"  {etiqueta}: {d.name}  {real:.2f}s")


if __name__ == "__main__":
    main()
