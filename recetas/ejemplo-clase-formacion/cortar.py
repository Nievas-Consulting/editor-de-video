"""Corta el crudo por tramos.json: deja corte.mp4 (video y voz pegados, con un fundido de 8 ms en
cada borde para que no haya clic) y words_corte.json (las palabras del crudo que caen dentro de
los tramos, llevadas al tiempo del corte).

Con una grabación real conviene volver a transcribir el corte (python transcribir.py --archivo
corte.mp4 --salida words_corte.json): whisper sobre el crudo entero adelanta los arranques y a veces
pega la cola de la toma anterior; sobre el corte, los tiempos quedan exactos.

Uso: python cortar.py
"""
import json
import os
import subprocess
from pathlib import Path

AQUI = Path(__file__).parent
CRUDO = Path(os.environ.get("RECETA_CRUDO", AQUI / "crudo" / "clase.mp4"))
FPS = 30


def main():
    tramos = json.load(open(AQUI / "tramos.json", encoding="utf-8"))["tramos"]
    # a cuadro entero: el video y el audio cortan en el mismo instante
    tramos = [(round(a * FPS) / FPS, round(b * FPS) / FPS) for a, b in tramos]
    v, au = [], []
    for i, (a, b) in enumerate(tramos):
        d = b - a
        v.append(f"[0:v]trim=start={a:.4f}:end={b:.4f},setpts=PTS-STARTPTS[v{i}]")
        au.append(f"[0:a]atrim=start={a:.4f}:end={b:.4f},asetpts=PTS-STARTPTS,"
                  f"afade=t=in:d=0.008,afade=t=out:st={d - 0.008:.4f}:d=0.008[a{i}]")
    n = len(tramos)
    fil = ";".join(v + au) + ";" + "".join(f"[v{i}][a{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=1[v][a]"
    (AQUI / "corte").mkdir(exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(CRUDO), "-filter_complex", fil, "-map", "[v]",
                    "-map", "[a]", "-r", str(FPS), "-c:v", "libx264", "-crf", "16", "-preset", "medium",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "320k", str(AQUI / "corte" / "corte.mp4")], check=True)
    crudo = json.load(open(AQUI / "words_crudo.json", encoding="utf-8"))
    out, t = [], 0.0
    for a, b in tramos:
        for w in crudo:
            if a - 0.02 <= w["start"] and w["end"] <= b + 0.02:
                out.append(dict(w, start=round(w["start"] - a + t, 3), end=round(min(w["end"], b) - a + t, 3)))
        t += b - a
    json.dump(out, open(AQUI / "words_corte.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{n} tramos, {t:.2f} s, {len(out)} de {len(crudo)} palabras -> corte/corte.mp4 y words_corte.json")


if __name__ == "__main__":
    main()
