"""Prueba de humo del comando instalado: simular, ejecutar y deshacer.

Uso: python .github/scripts/humo.py <comando>

Todo ocurre en una carpeta temporal con imagenes generadas.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image


def foto(ruta: Path) -> dict[str, str]:
    """Huella de cada archivo del usuario (excluye la carpeta de trabajo)."""
    return {
        p.relative_to(ruta).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in ruta.rglob("*")
        if p.is_file() and "_ORGANIZADOR" not in p.parts
    }


def main() -> None:
    comando = shutil.which(sys.argv[1])
    assert comando, f"no se encontro el comando {sys.argv[1]!r}"

    with tempfile.TemporaryDirectory() as temporal:
        base = Path(temporal) / "medios"
        (base / "sub").mkdir(parents=True)
        Image.new("RGB", (8, 6), (10, 20, 30)).save(base / "IMG_20240101_120000.png")
        shutil.copyfile(base / "IMG_20240101_120000.png", base / "sub" / "copia.png")
        Image.new("RGB", (8, 6), (200, 20, 30)).save(base / "IMG_20240202_120000.png")
        antes = foto(base)

        def correr(*extra: str) -> None:
            subprocess.run(
                [comando, str(base), "--procesos", "2", *extra],
                check=True,
                stdin=subprocess.DEVNULL,
                cwd=temporal,
                timeout=120,
            )

        correr()
        assert foto(base) == antes, "la simulacion movio archivos"
        assert list((base / "_ORGANIZADOR").glob("plan-*.csv")), "no hay plan CSV"

        correr("--ejecutar", "--forzar")
        despues = foto(base)
        assert sorted(despues.values()) == sorted(antes.values()), "se perdio contenido"
        assert any(n.startswith("Fotos/") for n in despues), despues
        assert any(n.startswith("BORRAR/") for n in despues), despues

        manifiestos = sorted((base / "_ORGANIZADOR").glob("manifiesto-*.jsonl"))
        assert manifiestos, "no hay manifiesto"
        correr("--deshacer", str(manifiestos[-1]), "--ejecutar")
        assert foto(base) == antes, "deshacer no restauro el arbol"

    print("humo OK")


if __name__ == "__main__":
    main()
