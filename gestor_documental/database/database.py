"""Acceso a SQLite: apertura, comprobación, migraciones y sesiones."""
from __future__ import annotations

import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Callable, Iterator

from alembic import command
from alembic.config import Config as ConfigAlembic
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ..errors import ErrorGestor

MIGRACIONES = Path(__file__).parent / "migrations"


def comprobar_sqlite(ruta: Path) -> None:
    """Lanza ErrorGestor si el archivo no es una base de datos íntegra."""
    try:
        with closing(sqlite3.connect(ruta)) as c:
            resultado = c.execute("PRAGMA integrity_check").fetchone()[0]
    except sqlite3.DatabaseError as e:
        resultado = str(e)
    if resultado != "ok":
        raise ErrorGestor(f"La base de datos {ruta.name} está dañada: {resultado}")


class BaseDatos:
    def __init__(self, ruta: Path, antes_de_migrar: Callable[[], object] | None = None):
        self.ruta = ruta
        self.antes_de_migrar = antes_de_migrar
        self.motor: Engine | None = None

    def abrir(self) -> None:
        existia = self.ruta.exists()
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        if existia:
            comprobar_sqlite(self.ruta)
        motor = create_engine(f"sqlite:///{self.ruta.as_posix()}")

        @event.listens_for(motor, "connect")
        def _pragmas(conexion, _registro):
            cursor = conexion.cursor()
            cursor.execute("PRAGMA busy_timeout=10000")
            cursor.execute("PRAGMA journal_mode=WAL")
            # FULL: cada paso del registro llega al disco antes de tocar un archivo.
            cursor.execute("PRAGMA synchronous=FULL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        try:
            self._migrar(motor, existia)
        except BaseException:
            motor.dispose()
            raise
        self.motor = motor
        self._sesiones = sessionmaker(motor, expire_on_commit=False)

    def _migrar(self, motor: Engine, existia: bool) -> None:
        cfg = ConfigAlembic()
        cfg.set_main_option("script_location", str(MIGRACIONES).replace("%", "%%"))
        guion = ScriptDirectory.from_config(cfg)
        with motor.connect() as c:
            actual = MigrationContext.configure(c).get_current_revision()
        if actual == guion.get_current_head():
            return
        if actual and actual not in {r.revision for r in guion.walk_revisions()}:
            raise ErrorGestor("La base de datos fue creada por una versión más reciente del "
                              "programa. Actualiza la aplicación; no se ha modificado nada.")
        if existia and actual and self.antes_de_migrar:
            self.antes_de_migrar()
        with motor.begin() as c:
            cfg.attributes["connection"] = c
            command.upgrade(cfg, "head")

    def cerrar(self) -> None:
        if self.motor:
            self.motor.dispose()
            self.motor = None

    @contextmanager
    def sesion(self) -> Iterator[Session]:
        """Una transacción: se confirma al salir y se anula si hay un error."""
        if self.motor is None:
            raise ErrorGestor("La base de datos está cerrada.")
        with self._sesiones.begin() as s:
            yield s
