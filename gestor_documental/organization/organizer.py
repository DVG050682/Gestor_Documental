"""Acciones documentales de alto nivel que usa la interfaz."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from sqlalchemy import func, or_, select

from ..database.models import Documento, EstadoDoc, EstadoOp, Operacion, TipoOp, nuevo_uid
from ..errors import ErrorGestor, ErrorOperacion
from ..security.recovery_manager import ResultadoLote
from ..security.transaction_manager import GestorTransacciones
from .files import nombre_libre, validar_nombre
from .library import PAPELERA, PENDIENTE, es_auxiliar

DESCARGAS_INCOMPLETAS = {".crdownload", ".part", ".partial", ".tmp", ".download"}


@dataclass
class Entrante:
    ruta: Path
    tamano: int
    modificado: float


def listar_entrada(carpeta: Path) -> list[Entrante]:
    """Archivos pendientes en la carpeta de origen (incluye subcarpetas)."""
    if not carpeta.is_dir():
        raise ErrorGestor(f"No se encuentra la carpeta de origen {carpeta}")
    salida = []
    for base, dirs, nombres in os.walk(carpeta):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for n in nombres:
            ruta = Path(base) / n
            if es_auxiliar(n) or n.startswith(".") or ruta.suffix.lower() in DESCARGAS_INCOMPLETAS:
                continue
            try:
                if not ruta.is_symlink():
                    info = ruta.stat()
                    salida.append(Entrante(ruta, info.st_size, info.st_mtime))
            except OSError:
                continue  # desapareció mientras se listaba
    return sorted(salida, key=lambda e: e.modificado, reverse=True)


class Organizador:
    def __init__(self, tx: GestorTransacciones):
        self.tx, self.bd, self.bib = tx, tx.bd, tx.bib

    # --- consultas --------------------------------------------------------------------
    def documento(self, doc_id: int, estado: str = EstadoDoc.ACTIVO) -> Documento:
        with self.bd.sesion() as s:
            doc = s.get(Documento, doc_id)
        if doc is None or doc.estado != estado:
            raise ErrorOperacion("El documento ya no está disponible. Actualiza la lista.")
        return doc

    def listar(self, estado: str = EstadoDoc.ACTIVO, texto: str = "", limite: int | None = 500
               ) -> tuple[list[Documento], int]:
        filtro = [Documento.estado == estado]
        if texto:
            filtro.append(or_(*(c.icontains(texto, autoescape=True) for c in (
                Documento.ruta, Documento.tipo_documental, Documento.organismo, Documento.asunto))))
        with self.bd.sesion() as s:
            total = s.scalar(select(func.count()).select_from(Documento).where(*filtro))
            docs = list(s.scalars(select(Documento).where(*filtro)
                                  .order_by(Documento.actualizado.desc()).limit(limite)))
        return docs, total

    def operaciones(self, limite: int = 500, estado: str | None = None) -> list[Operacion]:
        consulta = select(Operacion).order_by(Operacion.id.desc()).limit(limite)
        if estado:
            consulta = consulta.where(Operacion.estado == estado)
        with self.bd.sesion() as s:
            return list(s.scalars(consulta))

    def estadisticas(self) -> dict[str, int]:
        with self.bd.sesion() as s:
            docs = dict(s.execute(select(Documento.estado, func.count()).group_by(Documento.estado)).all())
            ops = dict(s.execute(select(Operacion.estado, func.count()).group_by(Operacion.estado)).all())
        return {"organizados": docs.get(EstadoDoc.ACTIVO, 0), "papelera": docs.get(EstadoDoc.PAPELERA, 0),
                "revision": ops.get(EstadoOp.REVISION, 0) + sum(ops.get(e, 0) for e in EstadoOp.PENDIENTES),
                "errores": ops.get(EstadoOp.FALLIDA, 0)}

    # --- acciones ---------------------------------------------------------------------
    def _lote(self, descripcion: str, elementos: Iterable, accion: Callable[[object, int], int],
              progreso: Callable[[int, str], None]) -> ResultadoLote:
        """Un fallo en un archivo no impide tratar los demás; todos comparten lote."""
        resultado, lote = ResultadoLote(), self.tx.crear_lote(descripcion)
        for n, elemento in enumerate(elementos, 1):
            progreso(n, str(elemento))
            try:
                resultado.correctas.append(accion(elemento, lote))
            except (ErrorGestor, OSError) as e:
                nombre = elemento.name if isinstance(elemento, Path) else f"Documento {elemento}"
                resultado.errores.append(f"{nombre}: {e}")
        return resultado

    def incorporar(self, archivos: list[Path], carpeta: str, copiar: bool = False,
                   progreso: Callable[[int, str], None] = lambda n, t: None) -> ResultadoLote:
        destino = self.bib.carpeta(carpeta)
        tipo = TipoOp.COPIA if copiar else TipoOp.INCORPORACION

        def accion(archivo: Path, lote: int) -> int:
            if archivo.resolve().is_relative_to(self.bib.raiz):
                raise ErrorOperacion("El archivo ya está dentro de la biblioteca.")
            return self.tx.ejecutar(tipo, archivo, nombre_libre(destino / archivo.name), lote_id=lote,
                                    motivo=f"Incorporado manualmente a {carpeta}")
        return self._lote(f"Incorporar {len(archivos)} a {carpeta}", archivos, accion, progreso)

    def mover(self, ids: list[int], carpeta: str,
              progreso: Callable[[int, str], None] = lambda n, t: None) -> ResultadoLote:
        destino = self.bib.carpeta(carpeta)

        def accion(doc_id: int, lote: int) -> int:
            doc = self.documento(doc_id)
            actual = self.bib.fisica(doc.ruta)
            if actual.parent == destino:
                raise ErrorOperacion(f"{actual.name} ya está en esa carpeta.")
            return self.tx.ejecutar(TipoOp.MOVIMIENTO, actual, nombre_libre(destino / actual.name),
                                    documento_id=doc.id, lote_id=lote, sha_esperado=doc.sha256,
                                    motivo=f"Movido manualmente a {carpeta}")
        return self._lote(f"Mover {len(ids)} a {carpeta}", ids, accion, progreso)

    def renombrar(self, doc_id: int, nombre: str) -> int:
        doc = self.documento(doc_id)
        actual = self.bib.fisica(doc.ruta)
        validar_nombre(nombre)
        if Path(nombre).suffix.lower() != actual.suffix.lower():
            raise ErrorOperacion(f"El nombre debe conservar la extensión {actual.suffix}")
        return self.tx.ejecutar(TipoOp.MOVIMIENTO, actual, actual.with_name(nombre), documento_id=doc.id,
                                sha_esperado=doc.sha256, motivo="Renombrado manualmente")

    def a_papelera(self, ids: list[int],
                   progreso: Callable[[int, str], None] = lambda n, t: None) -> ResultadoLote:
        def accion(doc_id: int, lote: int) -> int:
            doc = self.documento(doc_id)
            actual = self.bib.fisica(doc.ruta)
            destino = self.bib.raiz / PAPELERA / nuevo_uid() / actual.name
            return self.tx.ejecutar(TipoOp.PAPELERA, actual, destino, documento_id=doc.id, lote_id=lote,
                                    sha_esperado=doc.sha256, motivo="Enviado a la papelera")
        return self._lote(f"Enviar {len(ids)} a la papelera", ids, accion, progreso)

    def restaurar(self, ids: list[int],
                  progreso: Callable[[int, str], None] = lambda n, t: None) -> ResultadoLote:
        def accion(doc_id: int, lote: int) -> int:
            doc = self.documento(doc_id, EstadoDoc.PAPELERA)
            actual = self.bib.fisica(doc.ruta)
            # Sin ruta previa (índice reconstruido) va a pendientes de revisión.
            previa = (self.bib.fisica(doc.ruta_previa) if doc.ruta_previa
                      else self.bib.raiz / PENDIENTE / actual.name)
            return self.tx.ejecutar(TipoOp.RESTAURACION, actual, nombre_libre(previa), documento_id=doc.id,
                                    lote_id=lote, sha_esperado=doc.sha256, motivo="Restaurado de la papelera")
        return self._lote(f"Restaurar {len(ids)} de la papelera", ids, accion, progreso)
