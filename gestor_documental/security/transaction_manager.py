"""Motor de operaciones sobre archivos.

Regla central: todo se anota en la base de datos ANTES de tocar el disco, y el original
solo desaparece cuando hay una copia verificada con su nombre definitivo. Tras un fallo o
un corte de corriente, `conciliar` mira qué hay realmente en el disco y decide.
"""
from __future__ import annotations

import logging
import shutil
from pathlib import Path
from threading import RLock

from sqlalchemy import select

from ..database.database import BaseDatos
from ..database.models import (Documento, EstadoDoc, EstadoOp, Lote, Operacion, TipoOp, ahora,
                               nuevo_uid)
from ..errors import ErrorOperacion
from ..organization.files import (MAX_RUTA, borrar_archivo, coincide, con_reintentos,
                                  copiar_a_disco, hash_archivo, renombrar_sin_sobrescribir)
from ..organization.library import PAPELERA, PREFIJO, SUFIJO_PARCIAL, Biblioteca

log = logging.getLogger(__name__)


class GestorTransacciones:
    def __init__(self, bd: BaseDatos, biblioteca: Biblioteca, candado: RLock):
        self.bd = bd
        self.bib = biblioteca
        self.candado = candado
        self.forzar_copia = False  # las pruebas simulan así el paso entre discos distintos

    def _punto(self, nombre: str) -> None:
        """Punto de control; las pruebas lo sustituyen para simular cortes de corriente."""

    # --- API --------------------------------------------------------------------------
    def crear_lote(self, descripcion: str) -> int:
        with self.bd.sesion() as s:
            lote = Lote(descripcion=descripcion)
            s.add(lote)
            s.flush()
            return lote.id

    def ejecutar(self, tipo: str, origen: Path, destino: Path, *, documento_id: int | None = None,
                 motivo: str = "", actor: str = "usuario", lote_id: int | None = None,
                 relacionada_id: int | None = None, sha_esperado: str | None = None) -> int:
        """Mueve (o copia, si tipo es COPIA) un archivo. Devuelve el id de la operación."""
        with self.candado:
            self.bib.comprobar()
            if origen.is_symlink() or not origen.is_file():
                raise ErrorOperacion(f"No se encuentra el archivo {origen}")
            if len(str(destino)) > MAX_RUTA:
                raise ErrorOperacion(f"La ruta de destino es demasiado larga para Windows: {destino}")
            info = origen.stat()
            try:
                sha = hash_archivo(origen)
            except OSError as e:
                raise ErrorOperacion(f"No se puede leer {origen.name}: {e}") from e
            if sha_esperado and sha != sha_esperado:
                motivo = f"{motivo} [contenido modificado desde el último registro]".strip()
            op = self._registrar(tipo=tipo, origen=self.bib.logica(origen),
                                 destino=self.bib.logica(destino), sha256=sha, tamano=info.st_size,
                                 documento_id=documento_id, motivo=motivo, actor=actor,
                                 lote_id=lote_id, relacionada_id=relacionada_id)
            try:
                self._punto("registrada")
                if destino.exists():
                    raise ErrorOperacion(f"Ya existe un archivo en {destino}")
                destino.parent.mkdir(parents=True, exist_ok=True)
                mismo_disco = info.st_dev == destino.parent.stat().st_dev
                if tipo == TipoOp.COPIA or self.forzar_copia or not mismo_disco:
                    self._mover_copiando(op, origen, destino, sha, info)
                else:
                    self._mover_renombrando(origen, destino, sha)
                self._cerrar(op.id, EstadoOp.COMPLETADA, "Correcto")
            except Exception as e:
                log.warning("Operación %s: %s", op.id, type(e).__name__)
                # El disco manda: puede que el movimiento sí terminara y fallara el registro.
                estado = self.conciliar(op.id, str(e))
                if estado != EstadoOp.COMPLETADA:
                    raise ErrorOperacion(str(e)) from e
            return op.id

    def eliminar(self, documento_id: int, confirmacion: str) -> int:
        """Borrado definitivo: solo desde la papelera y con confirmación escrita."""
        if confirmacion != "ELIMINAR":
            raise ErrorOperacion("La eliminación definitiva requiere escribir ELIMINAR.")
        with self.candado:
            self.bib.comprobar()
            with self.bd.sesion() as s:
                doc = s.get(Documento, documento_id)
            if doc is None or doc.estado != EstadoDoc.PAPELERA:
                raise ErrorOperacion("Solo se puede eliminar un documento que esté en la papelera.")
            ruta = self.bib.fisica(doc.ruta)
            op = self._registrar(tipo=TipoOp.ELIMINACION, origen=doc.ruta, destino=None,
                                 sha256=doc.sha256, tamano=doc.tamano, documento_id=doc.id,
                                 motivo="Eliminación definitiva confirmada por el usuario")
            self._punto("registrada")
            try:
                if ruta.exists():
                    borrar_archivo(ruta)
                self._punto("borrada")
                self._cerrar(op.id, EstadoOp.COMPLETADA, "Eliminado definitivamente")
            except Exception as e:
                if self.conciliar(op.id, str(e)) != EstadoOp.COMPLETADA:
                    raise ErrorOperacion(f"No se pudo eliminar: {e}") from e
            return op.id

    def retirar_carpeta_vacia(self, carpeta: Path, lote_id: int) -> None:
        with self.candado:
            op = self._registrar(tipo=TipoOp.CARPETA, origen=self.bib.logica(carpeta), destino=None, lote_id=lote_id,
                                 motivo="Carpeta que ha quedado vacía al reorganizar")
            self._punto("carpeta_registrada")
            try:
                carpeta.rmdir()  # Windows se niega si contiene algo
                self._cerrar(op.id, EstadoOp.COMPLETADA, "Carpeta vacía retirada")
            except OSError as e:
                self._cerrar(op.id, EstadoOp.FALLIDA, f"La carpeta se conserva: {e.strerror}")

    # --- pasos ------------------------------------------------------------------------
    def _registrar(self, **datos) -> Operacion:
        with self.bd.sesion() as s:
            if datos.get("documento_id") is not None and s.scalar(
                    select(Operacion.id).where(Operacion.documento_id == datos["documento_id"],
                                               Operacion.estado.in_(EstadoOp.PENDIENTES))):
                raise ErrorOperacion("El documento tiene una operación sin terminar. "
                                     "Reinicia el programa para recuperarla.")
            op = Operacion(uid=nuevo_uid(), **datos)
            s.add(op)
            return op

    def _estado(self, op_id: int, estado: str) -> None:
        with self.bd.sesion() as s:
            s.get(Operacion, op_id).estado = estado

    def _parcial(self, op: Operacion) -> Path:
        # El uid lo hace inconfundible: si existe, es nuestro.
        return self.bib.fisica(op.destino).with_name(f".{op.uid}{SUFIJO_PARCIAL}")

    def _mover_renombrando(self, origen: Path, destino: Path, sha: str) -> None:
        renombrar_sin_sobrescribir(origen, destino)
        self._punto("renombrada")
        if hash_archivo(destino) != sha:
            renombrar_sin_sobrescribir(destino, origen)
            raise ErrorOperacion("El archivo cambió durante el movimiento; se ha devuelto a su sitio.")

    def _mover_copiando(self, op: Operacion, origen: Path, destino: Path, sha: str, info) -> None:
        if shutil.disk_usage(destino.parent).free < info.st_size + 10 * 1024 * 1024:
            raise ErrorOperacion("No hay espacio suficiente en el disco de destino.")
        parcial = self._parcial(op)
        copiar_a_disco(origen, parcial)
        self._punto("copiando")
        if hash_archivo(parcial) != sha or hash_archivo(origen) != sha:
            raise ErrorOperacion("La copia no coincide con el original (¿se está modificando?).")
        self._estado(op.id, EstadoOp.COPIADA)
        self._punto("copiada")
        renombrar_sin_sobrescribir(parcial, destino)
        self._punto("renombrada")
        self._estado(op.id, EstadoOp.PUBLICADA)
        self._punto("publicada")
        if hash_archivo(destino) != sha:
            raise ErrorOperacion("La verificación del archivo en destino ha fallado.")
        if op.tipo == TipoOp.COPIA:
            return
        actual = origen.stat()
        if (actual.st_size, actual.st_mtime_ns) != (info.st_size, info.st_mtime_ns):
            raise ErrorOperacion("El original cambió durante el movimiento; se conserva.")
        borrar_archivo(origen)
        self._punto("original_borrado")

    # --- cierre y conciliación --------------------------------------------------------
    def _cerrar(self, op_id: int, estado: str, resultado: str) -> str:
        """Fija el estado final y actualiza el índice en la misma transacción."""
        with self.bd.sesion() as s:
            op = s.get(Operacion, op_id)
            op.estado, op.resultado, op.finalizada = estado, resultado, ahora()
            if estado == EstadoOp.COMPLETADA:
                self._aplicar(s, op)
        return estado

    def _aplicar(self, s, op: Operacion) -> None:
        if op.tipo in (TipoOp.MIGRACION, TipoOp.CARPETA):
            return
        if op.tipo == TipoOp.ELIMINACION:
            s.get(Documento, op.documento_id).estado = EstadoDoc.ELIMINADO
            return
        doc = s.get(Documento, op.documento_id) if op.documento_id else None
        if doc is None:
            doc = Documento(nombre_original=Path(op.origen).name, ruta=op.destino,
                            sha256=op.sha256, tamano=op.tamano)
            s.add(doc)
            s.flush()
            op.documento_id = doc.id
        a_papelera = op.destino.startswith(f"{PREFIJO}{PAPELERA}/")
        doc.ruta, doc.sha256, doc.tamano = op.destino, op.sha256, op.tamano
        doc.ruta_previa = op.origen if a_papelera else None
        doc.estado = (EstadoDoc.PAPELERA if a_papelera else
                      EstadoDoc.ACTIVO if op.destino.startswith(PREFIJO) else EstadoDoc.RETIRADO)
        if op.tipo == TipoOp.REVERSION:
            s.get(Operacion, op.relacionada_id).estado = EstadoOp.REVERTIDA

    def conciliar(self, op_id: int, causa: str = "Interrumpida") -> str | None:
        """Resuelve una operación a medias según el disco. None = unidad no conectada."""
        with self.candado:
            with self.bd.sesion() as s:
                op = s.get(Operacion, op_id)
            if op.estado not in EstadoOp.PENDIENTES:
                return op.estado
            if not all(self.bib.accesible(r) for r in (op.origen, op.destino) if r):
                return None
            origen = self.bib.fisica(op.origen)
            if op.tipo == TipoOp.MIGRACION:
                # El cambio de biblioteca se confirma al guardar la configuración.
                if self.bib.raiz == Path(op.destino).resolve():
                    return self._cerrar(op_id, EstadoOp.COMPLETADA, "Confirmada al recuperar")
                return self._cerrar(op_id, EstadoOp.FALLIDA, f"{causa}. La biblioteca sigue en "
                                    f"{op.origen}; puede quedar una copia parcial en {op.destino}")
            if op.tipo == TipoOp.CARPETA:
                if origen.exists():
                    return self._cerrar(op_id, EstadoOp.FALLIDA, f"{causa}. La carpeta se conserva")
                return self._cerrar(op_id, EstadoOp.COMPLETADA, "Confirmada al recuperar")
            if op.tipo == TipoOp.ELIMINACION:
                if origen.exists():
                    return self._cerrar(op_id, EstadoOp.FALLIDA, f"{causa}. Sigue en la papelera")
                return self._cerrar(op_id, EstadoOp.COMPLETADA, "Confirmada al recuperar")
            return self._conciliar_archivo(op, origen, self.bib.fisica(op.destino), causa)

    def _conciliar_archivo(self, op: Operacion, origen: Path, destino: Path, causa: str) -> str:
        parcial = self._parcial(op)
        hay_parcial = parcial.exists()
        destino_ok = coincide(destino, op.sha256)
        # Si el parcial ya no está y habíamos llegado a copiar, el destino lo pusimos nosotros.
        destino_nuestro = (destino_ok and not hay_parcial
                           and op.estado in (EstadoOp.COPIADA, EstadoOp.PUBLICADA))
        fallida = f"{causa}. El original sigue en su sitio"

        if op.tipo == TipoOp.COPIA:
            if destino_nuestro:
                return self._cerrar(op.id, EstadoOp.COMPLETADA, "Copia verificada al recuperar")
            if hay_parcial and origen.exists():
                borrar_archivo(parcial)
            return self._cerrar(op.id, EstadoOp.FALLIDA, fallida)

        if origen.exists():
            if destino_nuestro:
                if not coincide(origen, op.sha256):
                    return self._cerrar(op.id, EstadoOp.REVISION, f"{causa}. El original cambió "
                                        "durante el movimiento; se conservan ambos archivos")
                borrar_archivo(destino)  # copia sobrante: el original está verificado
            elif hay_parcial:
                borrar_archivo(parcial)
            return self._cerrar(op.id, EstadoOp.FALLIDA, fallida)

        if destino_ok:
            if hay_parcial:
                borrar_archivo(parcial)
            return self._cerrar(op.id, EstadoOp.COMPLETADA, "Movimiento verificado al recuperar")
        if not destino.exists() and coincide(parcial, op.sha256):
            con_reintentos(lambda: renombrar_sin_sobrescribir(parcial, destino))
            return self._cerrar(op.id, EstadoOp.COMPLETADA, "Recuperado desde la copia temporal")
        return self._cerrar(op.id, EstadoOp.REVISION, f"{causa}. No se encuentra una copia "
                            "verificada; revisa ambas rutas. No se ha borrado nada")
