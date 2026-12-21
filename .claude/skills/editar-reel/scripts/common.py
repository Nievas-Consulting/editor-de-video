"""Utilidades compartidas por todos los scripts del editor.

Regla del proyecto: las claves viven SOLO en .env (gitignoreado).
Ningun script recibe claves por argumento ni las imprime.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

def _raiz() -> Path:
    """Raíz del proyecto de edición.

    Los scripts se copian a proyectos nuevos (skill `editar-reel`), así que la
    raíz no puede ser siempre la carpeta padre del script: se busca en el
    directorio de trabajo primero, y se puede forzar con EDITOR_ROOT.
    """
    forzada = os.environ.get("EDITOR_ROOT")
    if forzada:
        return Path(forzada).resolve()
    cwd = Path.cwd().resolve()
    for cand in (cwd, *cwd.parents):
        if (cand / "work").is_dir() or (cand / "input").is_dir():
            return cand
    return Path(__file__).resolve().parent.parent


ROOT = _raiz()
INPUT = ROOT / "input"
WORK = ROOT / "work"
OUTPUT = ROOT / "output"
DOCS = ROOT / "docs"


def load_env(required: list[str] | None = None) -> dict[str, str]:
    """Lee .env de la raiz del proyecto y lo mete en os.environ."""
    env_path = ROOT / ".env"
    # En el servidor las claves llegan por el entorno y no hay .env
    if not env_path.exists() and not all(os.environ.get(k) for k in required or []):
        die(f"No existe {env_path}. Copia .env.example a .env y completa las claves.")

    values: dict[str, str] = {}
    lineas = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    for raw in lineas:
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key, val = key.strip(), val.strip().strip('"').strip("'")
        values[key] = val
        os.environ.setdefault(key, val)

    for key in required or []:
        values[key] = values.get(key) or os.environ.get(key, "")
        if not values[key]:
            die(f"Falta {key} en .env")
    return values


def run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    """Corre un comando externo y aborta si falla."""
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", **kwargs)
    if proc.returncode != 0:
        sys.stderr.write(proc.stdout or "")
        sys.stderr.write(proc.stderr or "")
        die(f"Fallo el comando: {' '.join(cmd[:3])}... (exit {proc.returncode})")
    return proc


def ffprobe(path: Path) -> dict:
    """Metadatos completos de un archivo de media."""
    proc = run(["ffprobe", "-v", "error", "-print_format", "json",
                "-show_format", "-show_streams", str(path)])
    return json.loads(proc.stdout)


def die(msg: str) -> None:
    sys.stderr.write(f"ERROR: {msg}\n")
    sys.exit(1)


def read_json(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: Path, data) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def fmt_ts(seconds: float) -> str:
    """Segundos -> M:SS.mmm (para leer timings a ojo)."""
    m, s = divmod(max(0.0, float(seconds)), 60)
    return f"{int(m)}:{s:06.3f}"


def find_source() -> Path:
    """Ubica el crudo: primero en input/, si no en la raiz del proyecto."""
    exts = {".mp4", ".mov", ".mkv", ".m4v", ".avi"}
    for folder in (INPUT, ROOT):
        if not folder.exists():
            continue
        hits = sorted(p for p in folder.iterdir()
                      if p.is_file() and p.suffix.lower() in exts)
        if hits:
            return hits[0]
    die("No encontré ningún video en input/ ni en la raíz del proyecto.")
