"""Graba tu escritorio (a 30 fps; el clip que se corta sale en 1920x1080) para las pantallas que no se pueden grabar en segundo plano:
apps de escritorio (la app de Claude, por ejemplo) o páginas que solo abren en tu navegador.

Ocupa tu pantalla mientras graba: deja la ventana maximizada, prende "No molestar" y oculta la barra de
tareas antes de empezar. Funciona en Windows (gdigrab de ffmpeg). En Mac, el equivalente es
`ffmpeg -f avfoundation -framerate 30 -i "1" salida.mkv`.

Los tiempos del archivo quedan con la hora real (-copyts): así se corta exacto con la hora que anotas
(o que marca la página con Date.now()) cuando pasa lo que quieres mostrar.

Uso: python scripts/pantalla/grabar_escritorio.py <salida.mkv> [--cursor]
       graba hasta que aparezca el archivo <salida.mkv>.parar (o hasta Ctrl+C), y cierra limpio.
     python scripts/pantalla/grabar_escritorio.py cortar <crudo.mkv> <hora_inicio_epoch_s> <duracion_s> <clip.mp4>
"""
import subprocess
import sys
import time
from pathlib import Path

if len(sys.argv) < 2:
    sys.exit(__doc__)

if sys.argv[1] == "cortar":
    crudo, t0, dur, sal = sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
    ini = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=start_time", "-of", "csv=p=0", crudo],
                               capture_output=True, text=True).stdout)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t0 - ini:.3f}", "-i", crudo, "-t", f"{dur:.3f}", "-an",
                    "-vf", "fps=30,scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", "14",
                    "-movflags", "+faststart", sal], check=True)
    print("LISTO", sal, f"desde {t0 - ini:.2f} s del crudo")
    sys.exit()

sal = Path(sys.argv[1])
parar = Path(str(sal) + ".parar")
parar.unlink(missing_ok=True)
cursor = "1" if "--cursor" in sys.argv else "0"
p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "gdigrab", "-framerate", "30", "-draw_mouse", cursor,
                      "-i", "desktop", "-copyts", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "10", str(sal)],
                     stdin=subprocess.PIPE)
print("GRABANDO. Para frenar: crea", parar, "o Ctrl+C", flush=True)
try:
    while not parar.exists() and p.poll() is None:
        time.sleep(0.2)
except KeyboardInterrupt:
    pass
if p.poll() is None:
    p.stdin.write(b"q")
    p.stdin.flush()
    p.wait(timeout=30)
parar.unlink(missing_ok=True)
print("FRENADO", sal, flush=True)
