"""El movimiento y la reversion no pisan un destino, aunque aparezca a ultima hora."""

from __future__ import annotations

import errno
import os
import sys
import tempfile
import unittest
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from mediaorg import ejecutor
from mediaorg.config import Configuracion, ModoOperacion
from mediaorg.ejecutor import ResumenEjecucion, deshacer, ejecutar_plan
from mediaorg.planificador import MOTIVO_ORGANIZAR, Movimiento, Plan
from mediaorg.rutas_seguras import ruta_del_sistema

_FECHA = 1_600_000_000


@contextmanager
def _carrera(*invisibles: Path) -> Iterator[None]:
    """Simula que las rutas aparecen justo despues de comprobar que estaban libres."""
    real = os.path.lexists
    ocultas = {ruta_del_sistema(ruta) for ruta in invisibles}

    def lexists(ruta):
        return False if str(ruta) in ocultas else real(ruta)

    with mock.patch.object(os.path, "lexists", lexists):
        yield


def _otro_volumen():
    return mock.patch.object(ejecutor, "mismo_volumen", return_value=False)


def _sin_enlaces_duros():
    """FAT y exFAT: `os.link` no esta soportado."""
    error = PermissionError(errno.EPERM, "Operation not permitted")
    return mock.patch.object(os, "link", side_effect=error)


def _sin_renombrado_exclusivo():
    return mock.patch.object(ejecutor, "_renombrar_sin_reemplazar", return_value=False)


class _Base(unittest.TestCase):
    def setUp(self) -> None:
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.base = Path(temporal.name).resolve()
        self.origen = self.base / "a.jpg"
        self.origen.write_bytes(b"mio")
        os.utime(self.origen, (_FECHA, _FECHA))
        self.destino = self.base / "Fotos" / "a.jpg"
        self.destino.parent.mkdir()
        self.manifiesto = self.base / "manifiesto.jsonl"

    def mover(self, operacion: ModoOperacion = ModoOperacion.MOVER) -> ResumenEjecucion:
        movimiento = Movimiento(
            origen=self.origen,
            destino=self.destino,
            tipo="foto",
            fuente="Camara",
            fecha_iso=None,
            origen_fecha="nombre",
            motivo=MOTIVO_ORGANIZAR,
            tamano=3,
        )
        cfg = Configuracion(
            raiz=self.base, simulacion=False, procesos=1, operacion=operacion
        )
        return ejecutar_plan(Plan(movimientos=[movimiento]), cfg, self.manifiesto)

    def assert_movido(self, resumen: ResumenEjecucion) -> None:
        self.assertEqual((resumen.aplicados, resumen.fallidos), (1, 0), resumen.errores)
        self.assertFalse(os.path.lexists(self.origen))
        self.assertEqual(self.destino.read_bytes(), b"mio")
        self.assertEqual(int(self.destino.stat().st_mtime), _FECHA)

    def assert_nada_pisado(self, resumen: ResumenEjecucion) -> None:
        self.assertEqual((resumen.aplicados, resumen.fallidos), (0, 1), resumen.errores)
        self.assertEqual(self.destino.read_bytes(), b"ajeno")
        self.assertEqual(self.origen.read_bytes(), b"mio")


class DestinoQueApareceAUltimaHora(_Base):
    """Con la plataforma real, sin forzar ninguna rama."""

    def test_al_mover_en_el_mismo_volumen(self) -> None:
        self.destino.write_bytes(b"ajeno")
        with _carrera(self.destino):
            resumen = self.mover()
        self.assert_nada_pisado(resumen)

    def test_al_mover_entre_volumenes(self) -> None:
        self.destino.write_bytes(b"ajeno")
        with _otro_volumen(), _carrera(self.destino):
            resumen = self.mover()
        self.assert_nada_pisado(resumen)

    def test_al_mover_entre_volumenes_sin_estorbos(self) -> None:
        with _otro_volumen():
            resumen = self.mover()
        self.assert_movido(resumen)


class AlCopiar(_Base):
    """`--copiar` tampoco pisa un destino que aparezca a ultima hora."""

    def test_copia_y_conserva_el_original(self) -> None:
        resumen = self.mover(ModoOperacion.COPIAR)
        self.assertEqual((resumen.aplicados, resumen.fallidos), (1, 0), resumen.errores)
        self.assertEqual(self.origen.read_bytes(), b"mio")
        self.assertEqual(self.destino.read_bytes(), b"mio")
        self.assertEqual(int(self.destino.stat().st_mtime), _FECHA)

    def test_no_pisa(self) -> None:
        self.destino.write_bytes(b"ajeno")
        with _carrera(self.destino):
            resumen = self.mover(ModoOperacion.COPIAR)
        self.assert_nada_pisado(resumen)

    def test_una_copia_a_medias_se_limpia_y_el_origen_queda(self) -> None:
        fallo = OSError(errno.ENOSPC, "disco lleno")
        with mock.patch.object(ejecutor.shutil, "copy2", side_effect=fallo):
            resumen = self.mover(ModoOperacion.COPIAR)
        self.assertEqual((resumen.aplicados, resumen.fallidos), (0, 1), resumen.errores)
        self.assertEqual(self.origen.read_bytes(), b"mio")
        self.assertFalse(os.path.lexists(self.destino))


class ReversionConOrigenReocupado(_Base):
    def _deshacer_con_origen_reocupado(self) -> None:
        self.assertEqual(self.mover().aplicados, 1)
        self.origen.write_bytes(b"ajeno")
        with _carrera(self.origen):
            resumen = deshacer(self.manifiesto, simulacion=False)
        self.assertEqual((resumen.aplicados, resumen.fallidos), (0, 1), resumen.errores)
        self.assertEqual(self.origen.read_bytes(), b"ajeno")
        self.assertEqual(self.destino.read_bytes(), b"mio")

    def test_en_el_mismo_volumen(self) -> None:
        self._deshacer_con_origen_reocupado()

    def test_entre_volumenes(self) -> None:
        with _otro_volumen():
            self._deshacer_con_origen_reocupado()

    def test_reversion_normal_entre_volumenes(self) -> None:
        with _otro_volumen():
            self.mover()
            resumen = deshacer(self.manifiesto, simulacion=False)
        self.assertEqual((resumen.aplicados, resumen.fallidos), (1, 0), resumen.errores)
        self.assertEqual(self.origen.read_bytes(), b"mio")
        self.assertFalse(os.path.lexists(self.destino))


class _BaseRamaPosix(_Base):
    """Fuerza la rama POSIX, que tambien se puede recorrer sobre NTFS."""

    def setUp(self) -> None:
        super().setUp()
        parche = mock.patch.object(ejecutor, "_ES_WINDOWS", False)
        parche.start()
        self.addCleanup(parche.stop)


class ConEnlacesDuros(_BaseRamaPosix):
    def test_mueve(self) -> None:
        self.assert_movido(self.mover())

    def test_no_pisa(self) -> None:
        self.destino.write_bytes(b"ajeno")
        with _carrera(self.destino):
            resumen = self.mover()
        self.assert_nada_pisado(resumen)

    def test_si_no_se_puede_quitar_el_origen_no_queda_duplicado(self) -> None:
        real = os.unlink
        origen_os = ruta_del_sistema(self.origen)

        def unlink(ruta, *args, **kwargs):
            if str(ruta) == origen_os:
                raise PermissionError(errno.EACCES, "denegado")
            return real(ruta, *args, **kwargs)

        with mock.patch.object(os, "unlink", unlink):
            resumen = self.mover()
        self.assertEqual((resumen.aplicados, resumen.fallidos), (0, 1), resumen.errores)
        self.assertEqual(self.origen.read_bytes(), b"mio")
        self.assertFalse(os.path.lexists(self.destino))

    def test_si_el_origen_desaparece_tras_enlazar_se_conserva_el_destino(self) -> None:
        """Borrar el destino aqui eliminaria la ultima copia del archivo."""
        real = os.unlink
        origen_os = ruta_del_sistema(self.origen)

        def unlink(ruta, *args, **kwargs):
            real(ruta, *args, **kwargs)
            if str(ruta) == origen_os:
                raise FileNotFoundError(errno.ENOENT, "ya no esta")

        with mock.patch.object(os, "unlink", unlink):
            resumen = self.mover()
        self.assert_movido(resumen)


class SinEnlacesDuros(_BaseRamaPosix):
    def test_mueve(self) -> None:
        with _sin_enlaces_duros():
            resumen = self.mover()
        self.assert_movido(resumen)

    def test_no_pisa(self) -> None:
        self.destino.write_bytes(b"ajeno")
        with _sin_enlaces_duros(), _carrera(self.destino):
            resumen = self.mover()
        self.assert_nada_pisado(resumen)


class SinEnlacesDurosNiRenombradoExclusivo(_BaseRamaPosix):
    def test_mueve_copiando(self) -> None:
        with _sin_enlaces_duros(), _sin_renombrado_exclusivo():
            resumen = self.mover()
        self.assert_movido(resumen)

    def test_no_pisa(self) -> None:
        self.destino.write_bytes(b"ajeno")
        with _sin_enlaces_duros(), _sin_renombrado_exclusivo(), _carrera(self.destino):
            resumen = self.mover()
        self.assert_nada_pisado(resumen)

    def test_una_copia_a_medias_se_limpia_y_el_origen_queda(self) -> None:
        fallo = OSError(errno.ENOSPC, "disco lleno")
        with _sin_enlaces_duros(), _sin_renombrado_exclusivo():
            with mock.patch.object(ejecutor.shutil, "copystat", side_effect=fallo):
                resumen = self.mover()
        self.assertEqual((resumen.aplicados, resumen.fallidos), (0, 1), resumen.errores)
        self.assertEqual(self.origen.read_bytes(), b"mio")
        self.assertFalse(os.path.lexists(self.destino))


class InterrupcionAlQuitarElOrigen(_BaseRamaPosix):
    """La senal llega al volver de `os.unlink`, con el origen ya borrado."""

    def _mover_interrumpido(self) -> None:
        real = os.unlink
        origen_os = ruta_del_sistema(self.origen)

        def unlink(ruta, *args, **kwargs):
            real(ruta, *args, **kwargs)
            if str(ruta) == origen_os:
                raise KeyboardInterrupt

        with mock.patch.object(os, "unlink", unlink):
            with self.assertRaises(KeyboardInterrupt):
                ejecutor._mover(self.origen, self.destino)
        self.assertEqual(self.destino.read_bytes(), b"mio")

    def test_con_enlace_duro(self) -> None:
        self._mover_interrumpido()

    def test_copiando_entre_volumenes(self) -> None:
        with _otro_volumen():
            self._mover_interrumpido()


@unittest.skipIf(os.name == "nt", "crear symlinks en Windows exige privilegios")
class EnlacesSimbolicos(_Base):
    def setUp(self) -> None:
        super().setUp()
        self.real = self.base / "real.bin"
        self.origen.rename(self.real)
        self.origen.symlink_to(self.real)

    def assert_sigue_siendo_enlace(self, resumen: ResumenEjecucion) -> None:
        self.assertEqual((resumen.aplicados, resumen.fallidos), (1, 0), resumen.errores)
        self.assertTrue(self.destino.is_symlink())
        self.assertFalse(os.path.lexists(self.origen))
        self.assertEqual(self.real.read_bytes(), b"mio")

    def test_con_enlaces_duros(self) -> None:
        self.assert_sigue_siendo_enlace(self.mover())

    def test_copiando(self) -> None:
        with _otro_volumen():
            resumen = self.mover()
        self.assert_sigue_siendo_enlace(resumen)


@unittest.skipUnless(
    sys.platform.startswith("linux") or sys.platform == "darwin",
    "renameat2 / renamex_np",
)
class RenombradoExclusivoNativo(_Base):
    def test_renombra_si_el_destino_esta_libre(self) -> None:
        self.assertTrue(ejecutor._renombrar_sin_reemplazar(str(self.origen), str(self.destino)))
        self.assertEqual(self.destino.read_bytes(), b"mio")
        self.assertFalse(self.origen.exists())

    def test_falla_si_el_destino_existe(self) -> None:
        self.destino.write_bytes(b"ajeno")
        with self.assertRaises(FileExistsError):
            ejecutor._renombrar_sin_reemplazar(str(self.origen), str(self.destino))
        self.assertEqual(self.destino.read_bytes(), b"ajeno")
        self.assertEqual(self.origen.read_bytes(), b"mio")


if __name__ == "__main__":
    unittest.main()
