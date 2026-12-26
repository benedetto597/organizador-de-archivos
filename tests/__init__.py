"""Pruebas del organizador. Solo usan `unittest` de la biblioteca estandar."""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path

# El codigo resuelve la raiz a su forma canonica. Si `TEMP` viene en formato
# corto 8.3 (`RUNNER~1` en los runners de Windows) o pasa por un enlace
# simbolico, las rutas que arman las pruebas no coincidirian con las del plan.
tempfile.tempdir = str(Path(tempfile.gettempdir()).resolve())

# Varias pruebas ejercen a proposito rutas de fallo (destino ocupado, archivo
# inexistente). Los avisos correspondientes son el comportamiento esperado y no
# deben ensuciar la salida de la suite.
logging.getLogger("mediaorg").addHandler(logging.NullHandler())
logging.getLogger("mediaorg").setLevel(logging.CRITICAL)
logging.getLogger("mediaorg").propagate = False
