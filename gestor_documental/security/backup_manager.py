"""Copias de seguridad de base de datos (índice, metadatos, historial) y configuración."""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import sqlite3
import tempfile
import zipfile
import zlib
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from threading import RLock

from ..config import Configuracion
from ..database.database import BaseDatos, comprobar_sqlite
from ..errors import ErrorGestor

log = logging.getLogger(__name__)
PATRON = re.compile(r"copia-(\d{8}-\d{6}-\d{6})-([a-z-]+)\.zip")
BD, CONFIG, MANIFIESTO = "gestor.db", "config.json", "manifiesto.json"


class GestorCopias:
    def __init__(self, carpeta: Path, bd: BaseDatos, config: Configuracion, candado: RLock):
        self.carpeta, self.bd, self.config, self.candado = carpeta, bd, config, candado
        self.aviso = ""  # problema con la segunda ubicación, para enseñarlo en la interfaz

    def listar(self) -> list[Path]:
        if not self.carpeta.is_dir():
            return []
        return sorted((p for p in self.carpeta.iterdir() if PATRON.fullmatch(p.name)), reverse=True)

    @staticmethod
    def describir(copia: Path) -> tuple[datetime, str]:
        fecha, motivo = PATRON.fullmatch(copia.name).groups()
        return datetime.strptime(fecha, "%Y%m%d-%H%M%S-%f"), motivo

    def crear(self, motivo: str = "manual") -> Path:
        with self.candado:
            self.carpeta.mkdir(parents=True, exist_ok=True)
            final = self.carpeta / f"copia-{datetime.now():%Y%m%d-%H%M%S-%f}-{motivo}.zip"
            with tempfile.TemporaryDirectory(dir=self.carpeta, prefix="tmp-") as t:
                copia_bd = Path(t) / BD
                # La API de copia de SQLite da una imagen coherente aunque la base esté en uso.
                with (closing(sqlite3.connect(self.bd.ruta)) as origen,
                      closing(sqlite3.connect(copia_bd)) as destino):
                    origen.backup(destino)
                comprobar_sqlite(copia_bd)
                contenido = {BD: copia_bd.read_bytes(),
                             CONFIG: json.dumps(self.config.como_dict(), ensure_ascii=False).encode()}
                manifiesto = {"formato": 1, "creada": datetime.now().isoformat(),
                              "sha256": {k: hashlib.sha256(v).hexdigest() for k, v in contenido.items()}}
                temporal = Path(t) / "copia.zip"
                with zipfile.ZipFile(temporal, "w", zipfile.ZIP_DEFLATED) as z:
                    for nombre, datos in contenido.items():
                        z.writestr(nombre, datos)
                    z.writestr(MANIFIESTO, json.dumps(manifiesto))
                with open(temporal, "rb+") as f:
                    os.fsync(f.fileno())
                self._leer(temporal)  # una copia que no se puede leer no es una copia
                os.replace(temporal, final)
            self._duplicar(final)
            self._purgar()
            return final

    def _duplicar(self, copia: Path) -> None:
        self.aviso = ""
        if not self.config.carpeta_copias:
            return
        try:
            shutil.copy2(copia, Path(self.config.carpeta_copias) / copia.name)
        except OSError as e:
            self.aviso = f"No se pudo guardar la copia en {self.config.carpeta_copias}: {e}"
            log.warning("Segunda ubicación de copias no disponible")

    def _purgar(self) -> None:
        """Solo caducan las automáticas; las manuales y previas a cambios se conservan."""
        automaticas = [c for c in self.listar() if self.describir(c)[1] == "automatica"]
        for vieja in automaticas[max(1, self.config.copias_automaticas_a_conservar):]:
            vieja.unlink(missing_ok=True)

    def crear_si_toca(self) -> Path | None:
        copias = self.listar()
        limite = datetime.now() - timedelta(days=max(1, self.config.dias_entre_copias))
        if copias and self.describir(copias[0])[0] > limite:
            return None
        return self.crear("automatica")

    @staticmethod
    def _leer(copia: Path) -> dict[str, bytes]:
        try:
            with zipfile.ZipFile(copia) as z:
                esperados = json.loads(z.read(MANIFIESTO))["sha256"]
                datos = {n: z.read(n) for n in (BD, CONFIG)}
            if any(hashlib.sha256(d).hexdigest() != esperados[n] for n, d in datos.items()):
                raise ValueError("el contenido no coincide con el manifiesto")
            return datos
        except (OSError, EOFError, zipfile.BadZipFile, zlib.error, ValueError, KeyError, TypeError,
                RuntimeError) as e:  # RuntimeError: marcas de cifrado o compresión alteradas
            raise ErrorGestor(f"La copia {copia.name} no es válida: {e}") from e

    def restaurar(self, copia: Path) -> Path:
        """Restaura índice, historial y preferencias. Devuelve la copia previa de seguridad.

        La carpeta de la biblioteca NO cambia: hacerlo aquí sería un cambio silencioso.
        """
        with self.candado:
            datos = self._leer(copia)
            nueva = self.bd.ruta.with_name("restaurando.db")
            nueva.write_bytes(datos[BD])
            try:
                comprobar_sqlite(nueva)
                previa = self.crear("antes-de-restaurar")
                self._sustituir(nueva)
                try:
                    self.bd.abrir()
                except Exception:
                    nueva.write_bytes(self._leer(previa)[BD])
                    self._sustituir(nueva)
                    self.bd.abrir()
                    raise
            finally:
                nueva.unlink(missing_ok=True)
            preferencias = json.loads(datos[CONFIG])
            for clave in ("copias_automaticas_a_conservar", "dias_entre_copias"):
                if isinstance(preferencias.get(clave), int):
                    setattr(self.config, clave, preferencias[clave])
            self.config.guardar()
            return previa

    def _sustituir(self, nueva: Path) -> None:
        self.bd.cerrar()
        with closing(sqlite3.connect(self.bd.ruta)) as c:
            ocupado = c.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0]
        wal = self.bd.ruta.with_name(self.bd.ruta.name + "-wal")
        if ocupado or (wal.exists() and wal.stat().st_size):
            self.bd.abrir()
            raise ErrorGestor("La base de datos está en uso; inténtalo de nuevo.")
        os.replace(nueva, self.bd.ruta)
