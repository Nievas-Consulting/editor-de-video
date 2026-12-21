"""Control del video rearmado: compara CUADROS, no tiempos.

Los tiempos ya los verifico verify_sync.py sobre el audio. Esto es otra cosa y
por eso es otro control: que el archivo que salio del ffmpeg tenga, en cada
segundo de la camara, el cuadro de pantalla que el plan promete. Un plan
correcto mal renderizado da exactamente el mismo desastre que un plan malo.

Para cada momento sorteado se saca el cuadro del rearmado y el cuadro que la
fuente tiene en el tiempo mapeado, y se comparan. En las zonas congeladas se
compara contra el ultimo cuadro del pedazo anterior, que es lo que deberia
haberse clonado.

Ademas se controla lo unico que puede pasar sin que se note: que el rearmado
este corrido un cuadro o dos. Para eso, en los momentos con movimiento, se
prueba tambien el cuadro vecino: si alguno de los vecinos se parece MAS que el
que toca, el rearmado esta corrido.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import numpy as np

W, H = 320, 180


def cuadro(path: str, t: float) -> np.ndarray | None:
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{max(0.0, t):.4f}", "-i", path,
         "-frames:v", "1", "-vf", f"scale={W}:{H}", "-pix_fmt", "gray",
         "-f", "rawvideo", "-"],
        capture_output=True)
    if len(r.stdout) < W * H:
        return None
    return np.frombuffer(r.stdout[: W * H], dtype=np.uint8).astype(np.float32)


def dif(a, b) -> float:
    return float(np.abs(a - b).mean()) if a is not None and b is not None else 999.0


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--linea", required=True)
    p.add_argument("--fuente", required=True)
    p.add_argument("--armado", required=True)
    p.add_argument("--por-pedazo", type=int, default=6)
    p.add_argument("--tolerancia", type=float, default=2.0)
    p.add_argument("--informe")
    a = p.parse_args()

    linea = json.load(open(a.linea, encoding="utf-8"))
    fps = 30.0
    rng = np.random.default_rng(7)
    hallazgos, pruebas = [], []

    for tr in linea:
        c0, c1 = tr["camara_desde"], tr["camara_hasta"]
        off = c0 - tr["pantalla_desde"]
        for t in rng.uniform(c0 + 1.0, c1 - 1.0, a.por_pedazo):
            ar = cuadro(a.armado, t)
            fu = cuadro(a.fuente, t - off)
            d = dif(ar, fu)
            # ¿hay movimiento aquí? si no, la prueba no distingue nada
            mov = dif(fu, cuadro(a.fuente, t - off + 0.5))
            fila = {"pedazo": tr["pedazo"], "camara": round(float(t), 2),
                    "dif": round(d, 2), "movimiento": round(mov, 2)}
            if mov > 1.0:
                vecinos = [dif(ar, cuadro(a.fuente, t - off + k / fps)) for k in (-2, -1, 1, 2)]
                fila["vecinos"] = [round(v, 2) for v in vecinos]
                if min(vecinos) < d - 0.5:
                    fila["motivo"] = "un cuadro vecino calza mejor: esta corrido"
                    hallazgos.append(fila)
            if d > a.tolerancia:
                fila["motivo"] = "el cuadro no es el que el plan promete"
                hallazgos.append(fila)
            pruebas.append(fila)

        # zona congelada: tiene que ser identica al ultimo cuadro del pedazo
        if tr["congelado_despues"] > 0.5:
            ult = cuadro(a.armado, c1 - 0.1)
            for t in (c1 + 0.3, c1 + tr["congelado_despues"] - 0.3):
                d = dif(cuadro(a.armado, t), ult)
                fila = {"pedazo": tr["pedazo"], "camara": round(t, 2),
                        "dif": round(d, 2), "zona": "congelado"}
                if d > 1.0:
                    fila["motivo"] = "el congelado no clona el ultimo cuadro"
                    hallazgos.append(fila)
                pruebas.append(fila)

    con_mov = [x for x in pruebas if x.get("movimiento", 0) > 1.0]
    print(f"pruebas {len(pruebas)}   con movimiento real {len(con_mov)}")
    print(f"diferencia mediana {np.median([x['dif'] for x in pruebas]):.2f}   "
          f"maxima {max(x['dif'] for x in pruebas):.2f}")
    print(f"hallazgos: {len(hallazgos)}")
    for h in hallazgos[:20]:
        print("  " + json.dumps(h, ensure_ascii=False))
    veredicto = "APROBADO" if not hallazgos else "RECHAZADO"
    print(f"\n{veredicto}")
    if a.informe:
        open(a.informe, "w", encoding="utf-8").write(json.dumps(
            {"veredicto": veredicto, "pruebas": pruebas, "hallazgos": hallazgos},
            indent=2, ensure_ascii=False))
    raise SystemExit(0 if not hallazgos else 1)


if __name__ == "__main__":
    main()
