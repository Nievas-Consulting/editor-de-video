"""Control de punta a punta del par entregado.

Prueba lo unico que el que edita va a hacer con estos dos archivos: apilarlos en
el segundo cero. Toma momentos al azar del video CORTADO, deshace las dos
traducciones (corte -> camara, camara -> pantalla original) y compara el cuadro
que salio con el cuadro de la fuente que deberia estar ahi.

Es distinto de verify_sync.py, que mira el audio y el plan. Este mira el archivo
final: un plan correcto mal renderizado da el mismo desastre que un plan malo, y
aquí ya hubo dos renders y un recorte encima.
"""
from __future__ import annotations

import argparse
import json
import subprocess

import numpy as np

W, H = 320, 180


def cuadro(path: str, t: float):
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{max(0.0, t):.4f}", "-i", path,
         "-frames:v", "1", "-vf", f"scale={W}:{H}", "-pix_fmt", "gray",
         "-f", "rawvideo", "-"], capture_output=True)
    if len(r.stdout) < W * H:
        return None
    return np.frombuffer(r.stdout[: W * H], dtype=np.uint8).astype(np.float32)


def dif(a, b):
    return float(np.abs(a - b).mean()) if a is not None and b is not None else 999.0


def tira(path: str, t0: float, dur: float, fps: int = 30):
    """Cuadros consecutivos de un tramo, en gris y chicos."""
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{max(0.0, t0):.4f}", "-i", path,
         "-t", f"{dur:.4f}", "-vf", f"fps={fps},scale={W}:{H}",
         "-pix_fmt", "gray", "-f", "rawvideo", "-"], capture_output=True)
    n = W * H
    return [np.frombuffer(r.stdout[i * n:(i + 1) * n], dtype=np.uint8).astype(np.float32)
            for i in range(len(r.stdout) // n)]


def cambio(cuadros) -> tuple[int, float]:
    """Indice del cuadro donde mas cambia la imagen, y cuanto."""
    if len(cuadros) < 2:
        return -1, 0.0
    d = [float(np.abs(cuadros[i] - cuadros[i - 1]).mean()) for i in range(1, len(cuadros))]
    k = int(np.argmax(d))
    return k + 1, d[k]


def control_cambios(segs, mov_path, sync_path, cortada_path, fps, tol_cuadros):
    """Donde la pantalla CAMBIA, el cambio tiene que caer en el cuadro que toca.

    Es la mitad que de verdad prueba algo. Comparar cuadros en una pantalla
    quieta no distingue un archivo bien alineado de uno corrido diez segundos:
    los dos dan la misma imagen. Solo los momentos en que la pantalla cambia
    tienen la informacion para delatarlo, y en este material son 35 en 26
    minutos.
    """
    mv = json.load(open(mov_path, encoding="utf-8"))
    m, fm = np.array(mv["movimiento"]), mv["fps"]
    picos, i = [], 0
    while i < len(m):
        if m[i] > 2.0:
            j = i
            while j + 1 < len(m) and m[j + 1] > 0.5:
                j += 1
            picos.append(((i + j) / 2.0 / fm, float(m[i:j + 1].max())))
            i = j + 1
        else:
            i += 1

    filas, hallazgos = [], []
    for c_cam, pico in picos:
        s = next((x for x in segs
                  if x["ini"] + 0.6 <= c_cam <= x["fin"] - 0.6), None)
        if s is None:
            continue                       # el cambio no sobrevivio al corte
        # momento exacto del cambio en la fuente ya sincronizada, a 30 fps
        k0, d0 = cambio(tira(sync_path, c_cam - 0.5, 1.0, fps))
        if k0 < 0 or d0 < 1.0:
            continue
        t_cam = c_cam - 0.5 + k0 / fps
        t_ren = s["nuevo_ini"] + (t_cam - s["ini"])
        k1, d1 = cambio(tira(cortada_path, t_ren - 0.5, 1.0, fps))
        desvio = (k1 - 15) if k1 >= 0 else 99
        fila = {"camara": round(t_cam, 3), "render": round(t_ren, 3),
                "salto_fuente": round(d0, 2), "salto_render": round(d1, 2),
                "desvio_cuadros": desvio}
        if abs(desvio) > tol_cuadros or d1 < 1.0:
            fila["motivo"] = "el cambio de pantalla no cae donde deberia"
            hallazgos.append(fila)
        filas.append(fila)
        print(f"   camara {t_cam:8.2f} -> render {t_ren:8.2f}   salto {d0:6.2f}/{d1:6.2f}"
              f"   desvio {desvio:+3d} cuadros")
    return filas, hallazgos


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--plan", required=True)
    p.add_argument("--pedazos", required=True)
    p.add_argument("--fuente-pantalla", required=True)
    p.add_argument("--pantalla-cortada", required=True)
    p.add_argument("--muestras", type=int, default=40)
    p.add_argument("--tolerancia", type=float, default=2.0)
    p.add_argument("--movimiento")
    p.add_argument("--pantalla-sync")
    p.add_argument("--tol-cuadros", type=int, default=1)
    a = p.parse_args()

    segs = json.load(open(a.plan, encoding="utf-8"))["segmentos"]
    ped = json.load(open(a.pedazos, encoding="utf-8"))["pedazos"]
    fin = segs[-1]["nuevo_ini"] + segs[-1]["duracion"]
    rng = np.random.default_rng(11)

    hallazgos, probados, congelados = [], 0, 0
    for t in np.sort(rng.uniform(0.5, fin - 0.5, a.muestras)):
        s = next(x for x in segs
                 if x["nuevo_ini"] <= t < x["nuevo_ini"] + x["duracion"])
        cam = s["ini"] + (t - s["nuevo_ini"])          # segundo de la camara
        q = next((x for x in ped
                  if x["b_desde"] + x["offset"] <= cam < x["b_hasta"] + x["offset"]), None)
        if q is None:                                   # cae en un congelado
            congelados += 1
            anterior = [x for x in ped if x["b_hasta"] + x["offset"] <= cam]
            if not anterior:
                continue                                # congelado del arranque
            q = anterior[-1]
            src = q["b_hasta"] - 0.05
            zona = "congelado"
        else:
            src = cam - q["offset"]
            zona = f"pedazo {q['i']}"
        d = dif(cuadro(a.pantalla_cortada, t), cuadro(a.fuente_pantalla, src))
        probados += 1
        fila = {"render": round(float(t), 2), "camara": round(cam, 2),
                "pantalla_original": round(src, 2), "zona": zona, "dif": round(d, 2)}
        if d > a.tolerancia:
            fila["motivo"] = "el cuadro no es el de la pantalla en ese momento"
            hallazgos.append(fila)
        print(f"   render {t:8.2f}  camara {cam:8.2f}  pantalla {src:8.2f}  "
              f"{zona:12s}  dif {d:6.2f}")

    cambios = []
    if a.movimiento and a.pantalla_sync:
        print("")
        print("--- donde la pantalla CAMBIA (la unica prueba que distingue) ---")
        filas, h2 = control_cambios(segs, a.movimiento, a.pantalla_sync,
                                    a.pantalla_cortada, 30, a.tol_cuadros)
        cambios = filas
        hallazgos.extend(h2)

    print(f"\nprobados {probados} ({congelados} en zona congelada)   "
          f"cambios comprobados {len(cambios)}   hallazgos {len(hallazgos)}")
    veredicto = "APROBADO" if not hallazgos else "RECHAZADO"
    print(veredicto)
    for h in hallazgos:
        print("  " + json.dumps(h, ensure_ascii=False))
    raise SystemExit(0 if not hallazgos else 1)


if __name__ == "__main__":
    main()
