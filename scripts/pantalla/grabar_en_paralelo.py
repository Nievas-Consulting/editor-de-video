"""Corre grabar_web.mjs partido en tramos, varios a la vez.

Como el reloj de la página es falso, cada tramo llega solo a su cuadro de arranque y los cuadros
salen idénticos a los de una grabación de corrido (se puede comprobar con dos corridas). Cada
tramo abre su propio navegador.

Uso:
    python scripts/pantalla/grabar_en_paralelo.py --hasta 900 --tramo 300 --procesos 3 -- \
        --url scripts/pantalla/prueba/panel.html --dir work/pantalla/c --acciones acciones.json

Todo lo que va después de `--` pasa tal cual a grabar_web.mjs (menos --desde y --hasta, que los
pone este script).
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

GRABADOR = Path(__file__).with_name("grabar_web.mjs")


def main():
    if "--" not in sys.argv:
        sys.exit("falta `--` antes de los argumentos de grabar_web.mjs")
    corte = sys.argv.index("--")
    ap = argparse.ArgumentParser()
    ap.add_argument("--hasta", type=int, required=True, help="cuadros totales")
    ap.add_argument("--desde", type=int, default=0)
    ap.add_argument("--tramo", type=int, default=300, help="cuadros por proceso")
    ap.add_argument("--procesos", type=int, default=4)
    a = ap.parse_args(sys.argv[1:corte])
    resto = sys.argv[corte + 1:]

    trabajos = [["node", str(GRABADOR), *resto, "--desde", str(d), "--hasta", str(min(a.hasta, d + a.tramo))]
                for d in range(a.desde, a.hasta, a.tramo)]
    print(len(trabajos), "tramos")
    vivos, t0 = [], time.time()
    while trabajos or vivos:
        while trabajos and len(vivos) < a.procesos:
            cmd = trabajos.pop(0)
            vivos.append((subprocess.Popen(cmd, stdout=subprocess.DEVNULL), cmd))
        for p, cmd in list(vivos):
            if p.poll() is not None:
                vivos.remove((p, cmd))
                print(f"  {'ok' if p.returncode == 0 else 'FALLO'}: cuadros {cmd[-3]} a {cmd[-1]}", flush=True)
                if p.returncode:
                    sys.exit(1)
        time.sleep(0.5)
    print(f"listo en {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
