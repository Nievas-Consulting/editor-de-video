"""Arma el guion contra el que se verifica cada salida de `cut_variants.py`.

`verify_cut.py` compara el video cortado contra un guion. Contra el guion entero
las lineas que ese archivo no lleva se reportan como faltantes, y son faltantes
correctos: cada salida tiene que ir contra el suyo.

Dos modos, los mismos que `cut_variants.py`:

- `--modo variantes`: guion-hookN.txt = ese hook + todo el cuerpo.
- `--modo partes`: guion-hookN.txt = SOLO ese hook (una linea), y
                       guion-cuerpo.txt = todo lo que no es hook.

Uso:  python scripts/guion_variante.py --guion work/lote-0815/v1/guion-final.txt \
                                       --hooks 1,2,3,4 --salida-dir work/lote-0815/v1
      python scripts/guion_variante.py --guion work/lote-0830/Lunes/guion-final.txt \
                                       --hooks 1,2,3,4 --modo partes \
                                       --salida-dir work/lote-0830/Lunes
Sale: <salida-dir>/guion-hook1.txt ... y, en modo partes, guion-cuerpo.txt
"""
from __future__ import annotations

import argparse
from pathlib import Path


def lineas_de(guion: Path) -> list[str]:
    """Las lineas que el selector considera: sin comentarios ni vacias."""
    return [ln.strip() for ln in guion.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.strip().startswith("#")]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--guion", required=True)
    ap.add_argument("--hooks", required=True)
    ap.add_argument("--modo", choices=("variantes", "partes"), default="variantes")
    ap.add_argument("--salida-dir", required=True)
    args = ap.parse_args()

    lineas = lineas_de(Path(args.guion))
    hooks = [int(x) for x in args.hooks.split(",") if x.strip()]
    fuera = [h for h in hooks if h > len(lineas)]
    if fuera:
        raise SystemExit(f"El guion tiene {len(lineas)} lineas; no existe(n) {fuera}.")

    cuerpo = [ln for i, ln in enumerate(lineas, 1) if i not in hooks]
    if args.modo == "partes" and not cuerpo:
        raise SystemExit("Todas las líneas del guion son hooks: no hay cuerpo.")

    dst = Path(args.salida_dir)
    salidas = [(f"guion-hook{h}.txt",
                [lineas[h - 1]] + (cuerpo if args.modo == "variantes" else []))
               for h in hooks]
    if args.modo == "partes":
        salidas.append(("guion-cuerpo.txt", cuerpo))

    for nombre, texto in salidas:
        salida = dst / nombre
        salida.write_text("\n".join(texto) + "\n", encoding="utf-8")
        print(f"-> {salida}  ({len(texto)} líneas)")


if __name__ == "__main__":
    main()
