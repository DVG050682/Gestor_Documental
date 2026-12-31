"""Punto de unión del motor local. No depende de la interfaz gráfica."""
from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from threading import RLock

from .ai.ai_manager import GestorIA
from .alerts.alert_manager import GestorAlertas
from .config import Configuracion
from .database.database import BaseDatos
from .documents.duplicate_detector import DetectorDuplicados
from .errors import BibliotecaNoDisponible, ErrorConfiguracion
from .organization.files import se_solapan
from .organization.inbox import Bandeja
from .organization.library import Biblioteca
from .organization.organizer import Organizador
from .organization.reorganization import Reorganizador
from .people.people_manager import GestorPersonas
from .relations.relationship_manager import GestorRelaciones
from .search.assistant import Asistente
from .search.search_engine import Buscador
from .security.backup_manager import GestorCopias
from .security.document_backup import CopiaDocumentos
from .security.instance_lock import BloqueoInstancia
from .security.recovery_manager import GestorRecuperacion
from .security.transaction_manager import GestorTransacciones
from .timeline.timeline_manager import Cronologia


class Servicios:
    def __init__(self, datos: Path):
        self.datos = datos
        self.candado = RLock()  # una sola operación sobre archivos a la vez
        self.avisos: list[str] = []
        self.biblioteca: Biblioteca | None = None
        self.tx: GestorTransacciones | None = None
        self.recuperacion: GestorRecuperacion | None = None
        self.organizador: Organizador | None = None
        self.bandeja: Bandeja | None = None
        self.duplicados: DetectorDuplicados | None = None
        self.reorganizador: Reorganizador | None = None
        self.buscador: Buscador | None = None
        self.asistente: Asistente | None = None
        self.relaciones: GestorRelaciones | None = None
        self.cronologia: Cronologia | None = None
        self.alertas: GestorAlertas | None = None
        self.copia_documentos: CopiaDocumentos | None = None
        self._bloqueo = BloqueoInstancia(datos / "gestor.lock")
        self._registro: RotatingFileHandler | None = None

    def iniciar(self) -> None:
        self._bloqueo.adquirir()
        try:
            self._iniciar_log()
            self.config = Configuracion.cargar(self.datos / "config.json")
            self.bd = BaseDatos(self.datos / "gestor.db",
                                antes_de_migrar=lambda: self.copias.crear("antes-de-actualizar"))
            self.copias = GestorCopias(self.datos / "copias", self.bd, self.config, self.candado)
            self.bd.abrir()
            self.ia, self.personas = GestorIA(self.bd, self.config), GestorPersonas(self.bd)
            self.ia.interrumpidas()
            if self.configurado:
                self._conectar(Biblioteca(Path(self.config.carpeta_destino), self.config.biblioteca_id))
                self._recuperar()
            if self.copias.crear_si_toca() and self.copias.aviso:
                self.avisos.append(self.copias.aviso)
            if self.copia_documentos and (aviso := self.copia_documentos.aviso()):
                self.avisos.append(aviso)
        except BaseException:
            self.cerrar()
            raise

    def cerrar(self) -> None:
        if hasattr(self, "bd"):
            self.bd.cerrar()
        if self._registro:
            logging.getLogger("gestor_documental").removeHandler(self._registro)
            self._registro.close()
            self._registro = None
        self._bloqueo.liberar()

    def _iniciar_log(self) -> None:
        """Registro técnico: solo identificadores y tipos de error, sin nombres de documentos."""
        (self.datos / "logs").mkdir(parents=True, exist_ok=True)
        self._registro = RotatingFileHandler(self.datos / "logs" / "gestor.log", maxBytes=1_000_000,
                                             backupCount=5, encoding="utf-8")
        self._registro.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        logger = logging.getLogger("gestor_documental")
        logger.setLevel(logging.INFO)
        logger.addHandler(self._registro)

    # --- carpetas ---------------------------------------------------------------------
    @property
    def configurado(self) -> bool:
        return bool(self.config.carpeta_destino)

    def validar_carpetas(self, origen: Path, destino: Path, anterior: Path | None = None) -> None:
        if not origen.is_dir():
            raise ErrorConfiguracion(f"No existe la carpeta de origen {origen}")
        if se_solapan(origen, destino):
            raise ErrorConfiguracion("La carpeta de origen y la biblioteca no pueden estar una dentro de otra.")
        for carpeta in (origen, destino):
            if se_solapan(carpeta, self.datos):
                raise ErrorConfiguracion("Esa carpeta contiene los datos internos del programa. Elige otra.")
            if getattr(sys, "frozen", False) and se_solapan(carpeta, Path(sys.executable).parent):
                raise ErrorConfiguracion("Ahí está instalado el programa. Elige otra carpeta.")
        if anterior and se_solapan(anterior, destino):
            raise ErrorConfiguracion("La nueva biblioteca no puede estar dentro de la actual, ni al revés.")

    def configurar(self, origen: Path, destino: Path) -> None:
        """Primera configuración. Después, la biblioteca solo cambia mediante migración."""
        if self.configurado:
            raise ErrorConfiguracion("La biblioteca ya está configurada: usa la migración.")
        self.validar_carpetas(origen, destino)
        biblioteca = Biblioteca.preparar(destino)
        self.config.carpeta_origen = str(origen.resolve())
        self.config.carpeta_destino = str(biblioteca.raiz)
        self.config.biblioteca_id = biblioteca.id
        try:
            self.config.guardar()
        except OSError:
            self.config.carpeta_origen = self.config.carpeta_destino = self.config.biblioteca_id = ""
            raise
        self._conectar(biblioteca)

    def cambiar_origen(self, origen: Path) -> None:
        self.validar_carpetas(origen, self.biblioteca.raiz)
        self.config.carpeta_origen = str(origen.resolve())
        self.config.guardar()

    def _conectar(self, biblioteca: Biblioteca) -> None:
        self.biblioteca = biblioteca
        self.tx = GestorTransacciones(self.bd, biblioteca, self.candado)
        self.recuperacion = GestorRecuperacion(self.tx)
        self.organizador = Organizador(self.tx)
        self.bandeja = Bandeja(self.bd, self.config, biblioteca, self.tx, self.organizador, self.ia, self.personas)
        self.duplicados = DetectorDuplicados(self.bd, biblioteca, self.bandeja, self.organizador)
        self.reorganizador = Reorganizador(self.bd, self.config, self.tx, self.recuperacion, self.copias, self.personas)
        self.buscador = Buscador(self.bd, biblioteca, self.personas)
        self.asistente = Asistente(self.bd, self.config, biblioteca, self.ia, self.buscador, self.bandeja)
        self.relaciones = GestorRelaciones(self.bd, self.config, self.ia, self.bandeja)
        self.cronologia = Cronologia(self.bd)
        self.alertas = GestorAlertas(self.bd, self.config, self.ia, self.bandeja, self.relaciones)
        self.buscador.alertas = self.alertas
        self.copia_documentos = CopiaDocumentos(self)

    def _recuperar(self) -> None:
        try:
            self.biblioteca.comprobar()
        except BibliotecaNoDisponible as e:
            self.avisos.append(str(e))
        resultado = self.recuperacion.recuperar_interrumpidas()
        if resultado:
            aplazadas = sum(e is None for e in resultado.values())
            self.avisos.append(f"Se han revisado {len(resultado)} operaciones interrumpidas"
                               + (f"; {aplazadas} quedan pendientes hasta que el disco o el archivo "
                                  "estén disponibles." if aplazadas else ". Consulta el historial."))

