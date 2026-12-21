"""Arma un proyecto de edición nuevo en el directorio actual.

Crea la estructura, copia los scripts del skill, deja el .gitignore y el
.env.example, e inicializa git. No pisa nada que ya exista.

Uso:  python <skill>/scripts/bootstrap.py [destino]
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
ORIGEN = SKILL / "scripts"

CARPETAS = ["input", "work", "work/audio", "work/frames", "work/proxy",
            "work/transcript", "output", "scripts", "docs"]

GITIGNORE = """# Secretos: NUNCA commitear
.env
.env.*
!.env.example

# Media pesada
input/
work/
output/
*.mp4
*.mov
*.wav
*.mp3
*.MP4
*.MOV

# ...pero los efectos SÍ se versionan: son assets del proyecto, no media pesada.
!composicion/assets/sfx/*.mp3

# Capturas de verificación
composicion/snapshots/

# Dependencias
node_modules/
__pycache__/
*.pyc
.venv/
venv/

.DS_Store
Thumbs.db
"""

ENV_EJEMPLO = """# Copiar a .env y completar. El .env real NUNCA se commitea.
ASSEMBLYAI_API_KEY=
FAL_KEY=
"""


def main() -> None:
    destino = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
    destino.mkdir(parents=True, exist_ok=True)
    print(f"Armando el proyecto en {destino}")

    for c in CARPETAS:
        (destino / c).mkdir(parents=True, exist_ok=True)

    copiados = 0
    for py in sorted(ORIGEN.glob("*.py")):
        if py.name == "bootstrap.py":
            continue
        dst = destino / "scripts" / py.name
        if not dst.exists():
            shutil.copy2(py, dst)
            copiados += 1
    print(f"  {copiados} script(s) copiados a scripts/")

    for nombre, contenido in ((".gitignore", GITIGNORE), (".env.example", ENV_EJEMPLO)):
        p = destino / nombre
        if not p.exists():
            p.write_text(contenido, encoding="utf-8")
            print(f"  {nombre} creado")

    if not (destino / ".git").exists():
        subprocess.run(["git", "init", "-q"], cwd=destino, check=False)
        print("  git inicializado")

    print("\nFalta:")
    print("  1. Copiar .env.example a .env y poner ASSEMBLYAI_API_KEY y FAL_KEY")
    print("  2. Poner el crudo en input/")
    print("  3. npx skills add heygen-com/hyperframes")
    print("  4. python scripts/probe_source.py")


if __name__ == "__main__":
    main()
