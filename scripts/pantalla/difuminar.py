"""Difuminado de datos sensibles en una grabación de pantalla, desde un JSON (ver difuminar.ejemplo.json).

Dos maneras, según dónde esté el dato:

  textos  Para páginas web que se graban con grabar_web.mjs. Arma la lista de textos que el
          grabador desenfoca en la página antes de cada captura (nombres de clientes, montos,
          teléfonos). La lista se puede escribir a mano ("textos") o sacar de un archivo de datos
          con una expresión regular ("extraer"): si mañana cambia un nombre en los datos, la lista
          se rehace sola y el desenfoque lo sigue tapando. Con "partes_de_nombres" también se
          difuminan el nombre y el apellido sueltos, por si la vista los corta.

  video   Para un video ya grabado (una captura de pantalla común, un celular filmando el monitor).
          Desenfoca rectángulos fijos ("zonas") entre dos segundos, con ffmpeg.

Uso:
    python scripts/pantalla/difuminar.py textos difuminar.json -o lista.json
        -> lista.json para: node grabar_web.mjs ... --difuminar lista.json
    python scripts/pantalla/difuminar.py video difuminar.json entrada.mp4 salida.mp4

La lista generada lleva datos reales de terceros: no se versiona (el .gitignore de recetas/ ya
ignora difuminar.json y _lista_*.txt; si la guardas en otro lado, que sea en work/).
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


def cargar(ruta):
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


def armar_textos(cfg, base):
    terminos = set(cfg.get("textos", []))
    nombres = set(cfg.get("nombres", []))
    for regla in cfg.get("extraer", []):
        fuente = (base / regla["archivo"]).read_text(encoding="utf-8")
        hallados = set(re.findall(regla["patron"], fuente))
        print(f"  {regla['archivo']}: {len(hallados)} con {regla['patron']!r}")
        terminos |= hallados
        if regla.get("son_nombres"):
            nombres |= hallados
    terminos |= nombres
    genericas = set(cfg.get("genericas", []))
    if cfg.get("partes_de_nombres"):
        for nombre in nombres:
            for parte in nombre.split():
                if len(parte) > 3 and parte not in genericas:
                    terminos.add(parte)

    # aviso de colisión: un término corto que también aparece dentro de un texto que no es un
    # nombre se difuminaría de más (por ejemplo "Sur" dentro de "Sucursal Sur")
    for regla in cfg.get("extraer", []):
        fuente = (base / regla["archivo"]).read_text(encoding="utf-8")
        for t in sorted(terminos):
            if len(t) > 6:
                continue
            otros = [c for c in re.findall(r"['\"]([^'\"]{10,})['\"]", fuente)
                     if t in c and not any(n in c for n in nombres)]
            if otros:
                print(f'  ojo: "{t}" también aparece en -> {otros[0][:70]}')
    lista = sorted(terminos, key=lambda x: (-len(x), x))
    return {"textos": lista, "selectores": cfg.get("selectores", [])}


def difuminar_video(cfg, entrada, salida):
    zonas = cfg.get("zonas", [])
    if not zonas:
        sys.exit("el JSON no tiene zonas")
    partes, ultimo = [], "0:v"
    for i, z in enumerate(zonas):
        x, y, w, h = (int(z[k]) for k in ("x", "y", "w", "h"))
        fuerza = int(z.get("fuerza", 20))
        cuando = f"between(t,{z.get('desde', 0)},{z.get('hasta', 1e9)})"
        partes.append(f"[0:v]crop={w}:{h}:{x}:{y},boxblur={fuerza}:2[z{i}]")
        partes.append(f"[{ultimo}][z{i}]overlay={x}:{y}:enable='{cuando}'[v{i}]")
        ultimo = f"v{i}"
    fil = ";".join(partes)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(entrada), "-filter_complex", fil,
                    "-map", f"[{ultimo}]", "-map", "0:a?", "-c:v", "libx264", "-crf", "17",
                    "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", str(salida)], check=True)
    print(f"{len(zonas)} zonas difuminadas -> {salida}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="modo", required=True)
    t = sub.add_parser("textos")
    t.add_argument("config")
    t.add_argument("-o", "--salida", default="lista_difuminar.json")
    v = sub.add_parser("video")
    v.add_argument("config")
    v.add_argument("entrada")
    v.add_argument("salida")
    a = ap.parse_args()
    cfg = cargar(a.config)
    if a.modo == "textos":
        lista = armar_textos(cfg, Path(a.config).resolve().parent)
        Path(a.salida).write_text(json.dumps(lista, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{len(lista['textos'])} textos y {len(lista['selectores'])} selectores -> {a.salida}")
    else:
        difuminar_video(cfg, a.entrada, a.salida)


if __name__ == "__main__":
    main()
