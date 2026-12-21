"""Capturas de la composicion en instantes elegidos, SIN renderizar.

Un render de 73 s tarda minutos; mirar si un grafico tapa la cara o si un
texto se sale de su caja tarda segundos. Este script abre `composicion/index.html`
en Chromium, planta el frame real del video debajo (extraido con ffmpeg), mueve
la linea de tiempo de GSAP al instante pedido y saca la captura.

Emula lo que hace el runtime de HyperFrames con los clips: un elemento con
`data-start` solo se ve dentro de su ventana. Sin eso todos los graficos
aparecerian encima al mismo tiempo.

Uso:  python scripts/vista_previa.py 5 9 36 44 51 62
      python scripts/vista_previa.py --bloques      # el medio de cada bloque
Sale: work/preview/t<seg>.png
"""
from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

from common import ROOT, WORK, die, read_json, run

PROY = ROOT / "composicion"
HTML = PROY / "index.html"
VIDEO = PROY / "reel_cortado.mp4"
SALIDA = WORK / "preview"

# El <video> se cambia por un <img> con el frame real ANTES de cargar la
# pagina, no despues: GSAP resuelve sus targets al crear el tween, asi que un
# reemplazo posterior deja los tweens del video apuntando a un elemento que ya
# no esta en el documento: y el achique del PIP no se ve (paso: el grafico
# aparecia encima de la cara en vez de al lado).
GUION_JS = """(t) => {
  document.querySelectorAll('[data-start]').forEach(el => {
    if (el.id === 'a-roll' || el.tagName === 'AUDIO' || el.id === 'root') return;
    const s = parseFloat(el.dataset.start || '0');
    const d = parseFloat(el.dataset.duration || '0');
    el.style.visibility = (t >= s && t <= s + d) ? 'visible' : 'hidden';
  });
  window.__timelines.main.seek(t);
  window.__timelines.main.pause();
}"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("tiempos", nargs="*", type=float)
    ap.add_argument("--bloques", action="store_true",
                    help="un cuadro por bloque, en el medio de su ventana")
    args = ap.parse_args()

    if not HTML.exists():
        die(f"Falta {HTML}. Corre build_composition.py primero.")

    tiempos = list(args.tiempos)
    if args.bloques or not tiempos:
        rep = read_json(WORK / "composicion_reporte.json")
        tiempos += [round((v["start"] + v["end"]) / 2, 2) for v in rep["visuales"]]
    tiempos = sorted(set(tiempos))

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        die("Falta playwright: pip install playwright && playwright install chromium")

    if SALIDA.exists():
        shutil.rmtree(SALIDA)
    SALIDA.mkdir(parents=True)

    geo = read_json(WORK / "source_info.json")["decision"]
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        pag = nav.new_page(viewport={"width": geo["render_w"], "height": geo["render_h"]})
        for t in tiempos:
            frame = SALIDA / f"src_{t}.jpg"
            run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                 "-ss", f"{t:.3f}", "-i", str(VIDEO), "-frames:v", "1",
                 "-q:v", "2", str(frame)])
            # El frame vive en work/, fuera del proyecto: se copia al lado del
            # HTML porque el navegador resuelve la ruta relativa a la pagina.
            tmp = PROY / "_preview_frame.jpg"
            shutil.copy(frame, tmp)
            html = re.sub(r"<video id=\"a-roll\"[^>]*></video>",
                          '<img id="a-roll" src="_preview_frame.jpg" '
                          'data-start="0" data-duration="99999" />',
                          HTML.read_text(encoding="utf-8"))
            if "<img id=\"a-roll\"" not in html:
                die("No pude cambiar el <video> por el frame: cambió el HTML.")
            pagina = PROY / "_preview.html"
            pagina.write_text(html, encoding="utf-8")
            pag.goto(pagina.as_uri())
            pag.evaluate(GUION_JS, t)
            pag.wait_for_timeout(120)
            destino = SALIDA / f"t{t:g}.png"
            pag.screenshot(path=str(destino))
            tmp.unlink(missing_ok=True)
            pagina.unlink(missing_ok=True)
            print(f"  t={t:6.2f}s -> {destino}")
        nav.close()
    print(f"\n{len(tiempos)} captura(s) en {SALIDA}")


if __name__ == "__main__":
    main()
