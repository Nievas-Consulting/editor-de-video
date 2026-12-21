"""Genera con fal.ai la textura de fondo de las placas. UNA sola imagen.

La clave sale de .env (FAL_KEY). Nunca por argumento.

La textura va DE FONDO y atenuada: no puede competir con el texto ni comerle
contraste. Por eso el prompt pide algo oscuro, sin foco, sin objetos y sin
texto: y despues el CSS la baja mas todavia con opacidad.

`seed` fijo: mismo prompt -> misma imagen, para que el render sea reproducible.

Uso:  python scripts/gen_texture.py [--prompt "..."] [--seed 7] [--modelo ...]
Sale: composicion/assets/img/textura-placas.jpg  (+ .json con lo que se pidio)
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

import requests

from common import ROOT, die, load_env, write_json

DESTINO = ROOT / "composicion" / "assets" / "img" / "textura-placas.jpg"
MODELO = "fal-ai/flux/schnell"

# Ojo con pedir "near-black" y "low contrast" a la vez: el modelo devuelve negro
# plano y no queda textura. Se pide un gris medio-oscuro con grano VISIBLE; la
# atenuacion final la hace el CSS, no el prompt.
PROMPT = (
    "abstract textured surface, dark slate gray and charcoal, "
    "visible fine grain, brushed concrete and risograph noise texture, "
    "soft radial light gradient from the upper left, gentle vignette, "
    "cinematic, tactile, monochrome, "
    "no text, no letters, no numbers, no logos, no objects, no people, no faces"
)
NEGATIVO = ("text, letters, watermark, logo, objects, people, faces, "
            "pure black, flat, empty, blown out, colorful, busy pattern")

# Rangos que tiene que cumplir la imagen para servir de fondo atenuado.
LUMA_MIN, LUMA_MAX = 25, 110   # ni negro plano ni fondo claro
DESVIO_MIN = 6.0               # si no varia, no es textura: es un rectangulo


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", default=PROMPT)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--modelo", default=MODELO)
    ap.add_argument("--ancho", type=int, default=1080)
    ap.add_argument("--alto", type=int, default=1920)
    args = ap.parse_args()

    load_env(required=["FAL_KEY"])
    headers = {"Authorization": f"Key {os.environ['FAL_KEY']}",
               "Content-Type": "application/json"}
    payload = {
        "prompt": args.prompt,
        "negative_prompt": NEGATIVO,
        "image_size": {"width": args.ancho, "height": args.alto},
        "num_images": 1,
        "seed": args.seed,
        "enable_safety_checker": True,
    }

    print(f"Generando textura con {args.modelo} ({args.ancho}x{args.alto}, seed {args.seed}) ...")
    r = requests.post(f"https://fal.run/{args.modelo}", headers=headers,
                      json=payload, timeout=300)
    if r.status_code >= 400:
        die(f"fal.ai respondió {r.status_code}: {r.text[:500]}")
    data = r.json()
    imgs = data.get("images") or []
    if not imgs:
        die(f"fal.ai no devolvió imágenes: {str(data)[:500]}")

    url = imgs[0]["url"]
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    blob = requests.get(url, timeout=300)
    blob.raise_for_status()
    DESTINO.write_bytes(blob.content)

    # Medir, no mirar: una textura que no varia es un rectangulo de color.
    from PIL import ImageStat
    from PIL import Image as PILImage
    with PILImage.open(DESTINO) as im:
        st = ImageStat.Stat(im.convert("L"))
        luma, desvio = st.mean[0], st.stddev[0]
        ancho_real, alto_real = im.size
    print(f"   luminancia media {luma:.1f} (rango útil {LUMA_MIN}-{LUMA_MAX}) · "
          f"desvío {desvio:.1f} (mínimo {DESVIO_MIN})")
    problemas = []
    if not (LUMA_MIN <= luma <= LUMA_MAX):
        problemas.append(f"luminancia {luma:.1f} fuera de [{LUMA_MIN},{LUMA_MAX}]")
    if desvio < DESVIO_MIN:
        problemas.append(f"desvío {desvio:.1f} < {DESVIO_MIN}: no tiene textura real")
    if (ancho_real, alto_real) != (args.ancho, args.alto):
        print(f"   NOTA: se pidió {args.ancho}x{args.alto} y devolvió "
              f"{ancho_real}x{alto_real} (el modelo redondea); se usa con "
              f"background-size: cover, así que no deforma.")

    write_json(DESTINO.with_suffix(".json"), {
        "luminancia_media": round(luma, 2),
        "desvio": round(desvio, 2),
        "apta": not problemas,
        "problemas": problemas,
        "modelo": args.modelo,
        "prompt": args.prompt,
        "negative_prompt": NEGATIVO,
        "seed": args.seed,
        "pedido": {"ancho": args.ancho, "alto": args.alto},
        "devuelto": {"ancho": imgs[0].get("width"), "alto": imgs[0].get("height")},
        "uso": "fondo de las placas, atenuada por CSS: no debe competir con el texto",
    })
    print(f"-> {DESTINO}  ({len(blob.content) / 1024:.0f} KB, "
          f"{ancho_real}x{alto_real})")
    if problemas:
        die("La textura no sirve de fondo: " + "; ".join(problemas)
            + "\n       Ajusta el prompt o el seed y vuelve a correr.")


if __name__ == "__main__":
    main()
