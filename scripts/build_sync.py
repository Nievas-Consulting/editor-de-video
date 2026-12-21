"""Rearma el video corto sobre la linea de tiempo del largo.

El corto (la pantalla) no es una copia corrida del largo (la camara): le faltan
pedazos del medio, uno por cada vez que se apreto pausa. Este script lo vuelve a
poner en su lugar: cada pedazo arranca en el segundo de la camara que le
corresponde, y los huecos que quedan se rellenan CONGELANDO el ultimo cuadro.

Se congela y no se pone negro por una razon concreta: el negro se lee como una
falla del video, el congelado se lee como que la pantalla no cambio mientras el
hablaba, que es exactamente lo que paso.

El audio se rearma igual que el video, y NO es un detalle: en esta grabacion el
microfono bueno es el de la pantalla (piso de ruido -60,9 dB contra -46,7 de la
camara, medido el 2026-09-09). Cada pedazo de audio va en el segundo que le toca
y los huecos de las pausas quedan en silencio, porque durante la pausa no se
grabo nada. Cada empalme lleva 10 ms de desvanecido para que no chasquee.

Uso:
  python scripts/build_sync.py --pedazos work/sync/pedazos.json \
         --fuente input/pantalla.mp4 --salida output/sync/pantalla-sync.mp4 \
         --dur-camara 1570.031667
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path


def corre(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"fallo: {' '.join(cmd[:6])}...\n{r.stderr[-2000:]}")


def arma_audio(fuente: str, ped: list[dict], dur: float, sr: int, destino: Path) -> None:
    """El audio del corto, puesto pedazo por pedazo en la linea del largo."""
    import wave

    import numpy as np

    crudo = destino.with_suffix(".fuente.wav")
    corre(["ffmpeg", "-v", "error", "-y", "-i", fuente, "-vn",
           "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(crudo)])
    with wave.open(str(crudo), "rb") as wf:
        x = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32)
    crudo.unlink(missing_ok=True)

    n = int(round(dur * sr))
    out = np.zeros(n, dtype=np.float32)
    f = int(0.010 * sr)                      # 10 ms de desvanecido en cada punta
    rampa = np.linspace(0.0, 1.0, f, dtype=np.float32)
    for q in ped:
        i0, i1 = int(round(q["b_desde"] * sr)), int(round(q["b_hasta"] * sr))
        i0, i1 = max(0, i0), min(len(x), i1)
        pieza = x[i0:i1].copy()
        if len(pieza) > 2 * f:
            pieza[:f] *= rampa
            pieza[-f:] *= rampa[::-1]
        j0 = int(round((q["b_desde"] + q["offset"]) * sr))
        j1 = min(n, j0 + len(pieza))
        if j1 > j0:
            out[j0:j1] = pieza[: j1 - j0]
    with wave.open(str(destino), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(np.clip(out, -32768, 32767).astype(np.int16).tobytes())


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--pedazos", required=True)
    p.add_argument("--fuente", required=True)
    p.add_argument("--salida", required=True)
    p.add_argument("--dur-camara", type=float, required=True)
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--crf", default="20")
    p.add_argument("--preset", default="veryfast")
    p.add_argument("--tmp", default="work/sync/piezas")
    p.add_argument("--con-audio", action="store_true",
                   help="rearma tambien el audio del corto sobre la linea del largo")
    p.add_argument("--sr", type=int, default=48000)
    a = p.parse_args()

    ped = json.load(open(a.pedazos, encoding="utf-8"))["pedazos"]
    tmp = Path(a.tmp)
    tmp.mkdir(parents=True, exist_ok=True)

    # Cuadro exacto donde arranca cada pieza en la linea de la camara.
    arranques = [0.0] + [q["b_desde"] + q["offset"] for q in ped[1:]] + [a.dur_camara]
    marcas = [round(t * a.fps) for t in arranques]
    cuadros = [marcas[k + 1] - marcas[k] for k in range(len(ped))]

    piezas, linea = [], []
    for k, q in enumerate(ped):
        antes = q["offset"] if k == 0 else 0.0          # aire inicial: aun no grababa
        if k < len(ped) - 1:
            despues = ped[k + 1]["offset"] - q["offset"]  # lo que duro la pausa
        else:
            despues = a.dur_camara - (q["b_hasta"] + q["offset"])
        despues = max(0.0, despues)

        # Un SOLO tpad con las dos puntas: encadenar dos tpad hace que el
        # segundo se ignore (probado el 2026-09-09, la pieza 1 salio 12,70 s
        # corta, justo el relleno del final que se perdio).
        # Y el largo NO se deja al azar del redondeo: se pide de mas y se
        # trunca por cuadro exacto, para que la suma de las piezas de igual a
        # la camara al cuadro y no con 30 ms de sobra cada una.
        f = tmp / f"pieza-{k+1:02d}.mp4"
        pad = []
        if antes > 0.001:
            pad += [f"start_duration={antes:.4f}", "start_mode=clone"]
        pad += [f"stop_duration={despues + 0.4:.4f}", "stop_mode=clone"]
        vf = f"fps={a.fps},tpad=" + ":".join(pad)
        corre(["ffmpeg", "-v", "error", "-y",
               "-ss", f"{q['b_desde']:.4f}", "-to", f"{q['b_hasta']:.4f}",
               "-i", a.fuente, "-an", "-vf", vf,
               "-c:v", "libx264", "-preset", a.preset, "-crf", a.crf,
               "-pix_fmt", "yuv420p", "-r", str(a.fps),
               "-frames:v", str(cuadros[k]), str(f)])
        piezas.append(f)
        linea.append({
            "pedazo": q["i"],
            "camara_desde": round(q["b_desde"] + q["offset"], 3),
            "camara_hasta": round(q["b_hasta"] + q["offset"], 3),
            "pantalla_desde": q["b_desde"], "pantalla_hasta": q["b_hasta"],
            "congelado_antes": round(antes, 3), "congelado_despues": round(despues, 3),
        })
        print(f"  pieza {k+1:2d}/{len(ped)}  pantalla {q['b_desde']:8.2f}-{q['b_hasta']:8.2f}"
              f"  ->  camara {q['b_desde']+q['offset']:8.2f}-{q['b_hasta']+q['offset']:8.2f}"
              f"   congelado {antes:5.2f}+{despues:5.2f}")

    pista = None
    if a.con_audio:
        pista = tmp / "audio.wav"
        arma_audio(a.fuente, ped, a.dur_camara, a.sr, pista)
        print(f"  audio rearmado -> {pista}")

    lista = tmp / "lista.txt"
    lista.write_text("".join(f"file '{f.resolve().as_posix()}'\n" for f in piezas),
                     encoding="utf-8")
    Path(a.salida).parent.mkdir(parents=True, exist_ok=True)
    if pista is None:
        corre(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0",
               "-i", str(lista), "-c", "copy", a.salida])
    else:
        corre(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0",
               "-i", str(lista), "-i", str(pista),
               "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
               "-c:a", "aac", "-b:a", "192k", "-ar", str(a.sr),
               "-movflags", "+faststart", a.salida])

    Path(a.pedazos).with_name("linea-de-tiempo.json").write_text(
        json.dumps(linea, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n-> {a.salida}")


if __name__ == "__main__":
    main()
