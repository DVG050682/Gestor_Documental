"""Recuperación al arrancar, deshacer operaciones, integridad y reconstrucción del índice."""
from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from sqlalchemy import select

from ..database.models import Documento, EstadoDoc, EstadoOp, Operacion, TipoOp, ahora
from ..errors import Cancelado, ErrorOperacion
from ..organization.files import hash_archivo
from ..organization.library import PAPELERA, PREFIJO
from .transaction_manager import GestorTransacciones

log = logging.getLogger(__name__)


@dataclass
class ResultadoLote:
    correctas: list[int] = field(default_factory=list)
    errores: list[str] = field(default_factory=list)


@dataclass
class Informe:
    comprobados: int = 0
    faltantes: list[tuple[int, str]] = field(default_factory=list)
    modificados: list[tuple[int, str, str, int]] = field(default_factory=list)  # id, ruta, sha, tamaño
    no_registrados: list[tuple[str, str, int]] = field(default_factory=list)  # ruta, sha, tamaño
    reubicados: list[tuple[int, str, str, str, int]] = field(default_factory=list)  # id, antes, ahora, sha, tamaño
    ilegibles: list[str] = field(default_factory=list)
    reaparecidos: list[tuple[int, str]] = field(default_factory=list)

    @property
    def correcto(self) -> bool:
        return not (self.faltantes or self.modificados or self.no_registrados
                    or self.reubicados or self.ilegibles or self.reaparecidos)


class GestorRecuperacion:
    def __init__(self, tx: GestorTransacciones):
        self.tx, self.bd, self.bib = tx, tx.bd, tx.bib

    # --- interrupciones ---------------------------------------------------------------
    def recuperar_interrumpidas(self) -> dict[int, str | None]:
        """Se ejecuta al arrancar. Devuelve {operación: estado final o None si aplazada}."""
        with self.bd.sesion() as s:
            ids = list(s.scalars(select(Operacion.id).where(
                Operacion.estado.in_(EstadoOp.PENDIENTES)).order_by(Operacion.id)))
        salida: dict[int, str | None] = {}
        for op_id in ids:
            try:
                salida[op_id] = self.tx.conciliar(op_id)
            except OSError as e:  # archivo bloqueado: se reintentará en el próximo arranque
                log.warning("Recuperación de %s aplazada: %s", op_id, type(e).__name__)
                salida[op_id] = None
        return salida

    # --- deshacer ---------------------------------------------------------------------
    def deshacer(self, op_id: int, lote_id: int | None = None, aceptar_modificado: bool = False) -> int:
        with self.tx.candado:
            with self.bd.sesion() as s:
                op = s.get(Operacion, op_id)
                if op is None or op.estado != EstadoOp.COMPLETADA or op.tipo not in TipoOp.REVERSIBLES:
                    raise ErrorOperacion("Esta operación no se puede deshacer.")
                posterior = s.scalar(select(Operacion.id).where(
                    Operacion.documento_id == op.documento_id, Operacion.id > op.id,
                    Operacion.estado == EstadoOp.COMPLETADA, 
                    Operacion.tipo.not_in((TipoOp.REVERSION, *TipoOp.SOLO_DATOS))))
                if posterior:
                    raise ErrorOperacion(f"Deshaz antes la operación {posterior}, que es posterior.")
            actual = self.bib.fisica(op.destino)
            if not aceptar_modificado and actual.is_file() and hash_archivo(actual) != op.sha256:
                raise ErrorOperacion(f"{actual.name} se ha modificado después de la operación.")
            if op.tipo == TipoOp.COPIA:  # el original nunca se movió: la copia va a la papelera
                vuelta = self.bib.raiz / PAPELERA / op.uid / actual.name
            else:
                vuelta = self.bib.fisica(op.origen)
            return self.tx.ejecutar(TipoOp.REVERSION, actual, vuelta, documento_id=op.documento_id,
                                    motivo=f"Deshacer la operación {op.id}", lote_id=lote_id,
                                    relacionada_id=op.id, sha_esperado=op.sha256)

    def deshacer_lote(self, lote_id: int) -> ResultadoLote:
        with self.bd.sesion() as s:
            ids = list(s.scalars(select(Operacion.id).where(
                Operacion.lote_id == lote_id, Operacion.estado == EstadoOp.COMPLETADA,
                Operacion.tipo.in_(TipoOp.REVERSIBLES)).order_by(Operacion.id.desc())))
        if not ids:
            raise ErrorOperacion("El lote no tiene operaciones que deshacer.")
        nuevo = self.tx.crear_lote(f"Deshacer el lote {lote_id}")
        resultado = ResultadoLote()
        for op_id in ids:
            try:
                resultado.correctas.append(self.deshacer(op_id, nuevo))
            except (ErrorOperacion, OSError) as e:
                resultado.errores.append(f"Operación {op_id}: {e}")
        return resultado

    # --- integridad -------------------------------------------------------------------
    def revisar(self, progreso: Callable[[int, str], None] = lambda n, t: None,
                cancelado: Callable[[], bool] = lambda: False, rapido: bool = False) -> Informe:
        """Compara el índice con el disco. No modifica nada.

        Con `rapido` solo lee los archivos nuevos o con tamaño o fecha distintos; sin él, todos.
        """
        with self.tx.candado:
            self.bib.comprobar()
            with self.bd.sesion() as s:
                todos = list(s.scalars(select(Documento).where(Documento.estado.in_(
                    (EstadoDoc.ACTIVO, EstadoDoc.PAPELERA, EstadoDoc.FALTANTE)))))
            # Si otro documento ocupa hoy la ruta de uno que falta, la ruta es del presente.
            docs, desplazados = {}, []
            for d in sorted(todos, key=lambda d: d.estado != EstadoDoc.FALTANTE):
                if anterior := docs.get(d.ruta.casefold()):
                    desplazados.append(anterior)
                docs[d.ruta.casefold()] = d
            informe, vistos = Informe(), set()
            sueltos: list[tuple[str, str, int]] = []
            for n, archivo in enumerate(self.bib.archivos(), 1):
                if cancelado():
                    raise Cancelado("Comprobación cancelada.")
                progreso(n, archivo.name)
                ruta = self.bib.logica(archivo)
                vistos.add(ruta.casefold())
                doc = docs.get(ruta.casefold())
                try:
                    info = archivo.stat()
                    tamano = info.st_size
                    if (rapido and doc and doc.estado != EstadoDoc.FALTANTE and tamano == doc.tamano and
                            datetime.fromtimestamp(info.st_mtime, timezone.utc).replace(tzinfo=None)
                            <= doc.actualizado):
                        informe.comprobados += 1
                        continue
                    sha = hash_archivo(archivo)
                except OSError:
                    informe.ilegibles.append(ruta)
                    continue
                informe.comprobados += 1
                if doc is None:
                    sueltos.append((ruta, sha, tamano))
                elif doc.sha256 != sha:
                    informe.modificados.append((doc.id, ruta, sha, tamano))
                elif doc.estado == EstadoDoc.FALTANTE:
                    informe.reaparecidos.append((doc.id, ruta))

            faltan, candidatos = defaultdict(list), defaultdict(list)
            for clave, doc in docs.items():
                if clave not in vistos:
                    faltan[doc.sha256].append(doc)
            for doc in desplazados:
                faltan[doc.sha256].append(doc)
            for suelto in sueltos:
                candidatos[suelto[1]].append(suelto)
            for sha, perdidos in faltan.items():
                # Solo se empareja si no hay ninguna ambigüedad.
                if len(perdidos) == 1 and len(candidatos[sha]) == 1:
                    ruta, _, tamano = candidatos.pop(sha)[0]
                    informe.reubicados.append((perdidos[0].id, perdidos[0].ruta, ruta, sha, tamano))
                else:
                    informe.faltantes += [(d.id, d.ruta) for d in perdidos]
            informe.no_registrados = [x for grupo in candidatos.values() for x in grupo]
            return informe

    def reconstruir_indice(self, informe: Informe, aceptar_modificados: bool = False) -> int:
        """Ajusta el índice a lo que hay en disco. No mueve ni borra archivos."""
        papelera = f"{PREFIJO}{PAPELERA}/"
        cambios = 0

        def estado(ruta: str) -> str:
            return EstadoDoc.PAPELERA if ruta.startswith(papelera) else EstadoDoc.ACTIVO

        with self.tx.candado, self.bd.sesion() as s:
            def anotar(tipo, doc, origen, destino, motivo):
                nonlocal cambios
                cambios += 1
                s.add(Operacion(tipo=tipo, estado=EstadoOp.COMPLETADA, documento_id=doc.id,
                                origen=origen, destino=destino, sha256=doc.sha256, tamano=doc.tamano,
                                motivo=motivo, resultado="Solo índice", finalizada=ahora()))

            for ruta, sha, tamano in informe.no_registrados:
                doc = Documento(nombre_original=Path(ruta).name, ruta=ruta, sha256=sha,
                                tamano=tamano, estado=estado(ruta))
                s.add(doc)
                s.flush()
                anotar(TipoOp.REGISTRO, doc, ruta, ruta, "Archivo existente añadido al índice")
            for doc_id, antes, despues, _, _ in informe.reubicados:
                doc = s.get(Documento, doc_id)
                doc.ruta, doc.estado = despues, estado(despues)
                anotar(TipoOp.REUBICACION, doc, antes, despues, "Movido fuera del programa")
            for doc_id, ruta in informe.reaparecidos:
                doc = s.get(Documento, doc_id)
                doc.estado = estado(ruta)
                anotar(TipoOp.REAPARICION, doc, ruta, ruta, "El archivo vuelve a estar en el disco")
            for doc_id, ruta in informe.faltantes:
                doc = s.get(Documento, doc_id)
                if doc.estado != EstadoDoc.FALTANTE:
                    doc.estado = EstadoDoc.FALTANTE
                    anotar(TipoOp.AUSENCIA, doc, ruta, None, "Borrado o movido fuera del programa")
            for doc_id, ruta, sha, tamano in informe.modificados if aceptar_modificados else ():
                doc = s.get(Documento, doc_id)
                anterior, doc.sha256, doc.tamano = doc.sha256, sha, tamano
                doc.estado, doc.actualizado = estado(ruta), ahora()
                anotar(TipoOp.ACTUALIZACION, doc, ruta, ruta, f"Cambio aceptado; hash anterior {anterior}")
        return cambios

    def sincronizar(self, progreso: Callable[[int, str], None] = lambda n, t: None) -> tuple[Informe, int]:
        """Pone al día el índice tras cambios hechos en el Explorador de Windows.

        Los archivos editados no se aceptan solos: podrían estar dañados y lo decide el usuario.
        """
        with self.tx.candado:
            informe = self.revisar(progreso, rapido=True)
            return informe, self.reconstruir_indice(informe)
