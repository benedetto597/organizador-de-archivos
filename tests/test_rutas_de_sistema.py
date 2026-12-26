"""Directorios de sistema de Linux y macOS que el organizador rechaza."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path, PurePosixPath

from mediaorg import config
from mediaorg.config import Configuracion
from mediaorg.errores import ConfiguracionInvalida


def _zona(ruta: str, temporal: str | None = "/tmp", macos: bool = False) -> str | None:
    return config._zona_de_sistema_posix(
        PurePosixPath(ruta),
        None if temporal is None else PurePosixPath(temporal),
        macos=macos,
    )


class ReglasPosix(unittest.TestCase):
    """Logica pura: se prueba igual en Windows."""

    def test_directorios_de_sistema(self) -> None:
        for ruta in (
            "/", "/bin", "/boot", "/dev", "/etc", "/etc/nginx", "/lib", "/lib64",
            "/opt/programa", "/proc", "/run", "/sbin", "/snap", "/sys", "/usr",
            "/usr/share/imagenes", "/var", "/var/log", "/var/lib/datos",
        ):
            with self.subTest(ruta=ruta):
                self.assertIsNotNone(_zona(ruta))

    def test_carpetas_que_solo_comparten_nombre(self) -> None:
        for ruta in (
            "/home/ana/etc", "/home/ana/usr/bin", "/media/disco/var", "/mnt/nas/bin",
            "/srv/fotos", "/root/Descargas", "/etcetera", "/variado", "/home",
        ):
            with self.subTest(ruta=ruta):
                self.assertIsNone(_zona(ruta))

    def test_zonas_de_usuario_dentro_de_directorios_de_sistema(self) -> None:
        for ruta in (
            "/var/tmp/x", "/var/home/ana/Fotos", "/var/mnt/disco", "/var/media/disco",
            "/run/media/ana/USB", "/run/user/1000/gvfs/telefono", "/usr/home/ana",
        ):
            with self.subTest(ruta=ruta):
                self.assertIsNone(_zona(ruta))

    def test_la_carpeta_temporal_se_permite(self) -> None:
        temporal = "/var/folders/ab/T"
        self.assertIsNone(_zona(f"{temporal}/x", temporal))
        self.assertIsNone(_zona(temporal, temporal))
        self.assertIsNotNone(_zona("/var/folders/ab", temporal))

    def test_un_tmpdir_absurdo_no_desprotege(self) -> None:
        self.assertIsNotNone(_zona("/var/log", "/var"))
        self.assertIsNotNone(_zona("/etc", "/"))
        self.assertIsNotNone(_zona("/", "/"))
        self.assertIsNotNone(_zona("/etc", None))

    def test_directorios_de_macos(self) -> None:
        for ruta in (
            "/System", "/system/Library", "/Library/Preferences", "/Applications",
            "/private/etc", "/private/var/log",
        ):
            with self.subTest(ruta=ruta):
                self.assertIsNotNone(_zona(ruta, macos=True))

    def test_carpetas_de_usuario_en_macos(self) -> None:
        for ruta in (
            "/Users/ana/Applications", "/Users/ana/System", "/Volumes/USB/Library",
            "/private/tmp/x", "/private/var/tmp/x", "/System/Volumes/Data/Users/ana",
        ):
            with self.subTest(ruta=ruta):
                self.assertIsNone(_zona(ruta, macos=True))

    def test_las_reglas_de_macos_no_aplican_en_linux(self) -> None:
        self.assertIsNone(_zona("/Library", macos=False))
        self.assertIsNone(_zona("/Applications/fotos", macos=False))


@unittest.skipIf(os.name == "nt", "requiere rutas POSIX reales")
class ConfiguracionEnPosix(unittest.TestCase):
    def setUp(self) -> None:
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.base = Path(temporal.name)

    def test_rechaza_como_origen(self) -> None:
        for ruta in ("/", "/etc", "/usr", "/bin", "/var"):
            with self.subTest(ruta=ruta), self.assertRaises(ConfiguracionInvalida):
                Configuracion(raiz=Path(ruta), forzar_proyecto=True)

    def test_rechaza_como_destino(self) -> None:
        for ruta in ("/", "/etc/nuevo", "/usr/share"):
            with self.subTest(ruta=ruta), self.assertRaises(ConfiguracionInvalida):
                Configuracion(raiz=self.base, destino=Path(ruta), forzar_proyecto=True)

    def test_rechaza_un_enlace_que_apunta_al_sistema(self) -> None:
        enlace = self.base / "atajo"
        enlace.symlink_to("/etc")
        with self.assertRaises(ConfiguracionInvalida):
            Configuracion(raiz=enlace)

    def test_acepta_la_carpeta_temporal_con_nombres_de_sistema(self) -> None:
        for nombre in ("etc", "usr", "var", "bin"):
            with self.subTest(nombre=nombre):
                carpeta = self.base / nombre
                carpeta.mkdir()
                self.assertEqual(Configuracion(raiz=carpeta).raiz, carpeta.resolve())


if __name__ == "__main__":
    unittest.main()
