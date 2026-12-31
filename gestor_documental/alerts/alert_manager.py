"""Vencimientos: proponer, confirmar, resolver y saber cuándo toca avisar."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import date
from threading import Lock
from typing import Callable

from sqlalchemy import select

from ..ai import expiration_analyzer as analizador
from ..database.models import Alerta, EstadoAlerta, TextoExtraido, VencimientoRevisado
from ..documents.catalog import Ficha, fichas
from ..errors import Cancelado, ErrorGestor
from . import expiration_detector as detector

PROGRAMA, IA, USUARIO = "PROGRAMA", "IA", "USUARIO"
VENCIDA = -1
LOTE = 50


@dataclass
class Aviso:
    id: int
    fecha: date
    concepto: str
    persona: str
    ficha: Ficha | None
    estado: str
    origen: str
    motivo: str
    segura: bool
    antelacion: list[int]
    propia: bool  # la antelación es suya, no la general
    repetir_meses: int
    notas: str
    avisado: int | None

    def dias(self, hoy: date | None = None) -> int:
        return (self.fecha - (hoy or date.today())).days

    def cuando(self, hoy: date | None = None) -> str:
        n = self.dias(hoy)
        if n in (0, 1, -1):
            return {0: "hoy", 1: "mañana", -1: "ayer"}[n]
        return f"dentro de {n} días" if n > 0 else f"hace {-n} días"


def leer_antelacion(contenido: str) -> list[int]:
    """«60, 30, 7, 0» → [60, 30, 7, 0]"""
    partes = [p for p in re.split(r"[,;\s]+", contenido.strip()) if p]
    if not partes or any(not p.isdigit() or int(p) > 3650 for p in partes):
        raise ErrorGestor("Escribe los días de antelación separados por comas, por ejemplo: 60, 30, 7, 0.")
    return sorted({int(p) for p in partes}, reverse=True)


class GestorAlertas:
    def __init__(self, bd, config, ia=None, bandeja=None, relaciones=None):
        self.bd, self.config, self.ia, self.bandeja, self.relaciones = bd, config, ia, bandeja, relaciones
        self._candado = Lock()

    # --- consultas --------------------------------------------------------------------
    def _antelacion(self, a: Alerta) -> list[int]:
        dias = a.antelacion if a.antelacion is not None else self.config.avisos_antelacion
        return sorted({d for d in dias if type(d) is int and d >= 0}, reverse=True) or [0]

    def listar(self, estados: tuple[str, ...] = EstadoAlerta.ACTIVAS, documento_id: int | None = None) -> list[Aviso]:
        """Por fecha. Las de un documento que ya no está en la biblioteca no salen, pero se conservan."""
        vivas = fichas(self.bd)
        consulta = select(Alerta).where(Alerta.estado.in_(estados)).order_by(Alerta.fecha, Alerta.id)
        if documento_id is not None:
            consulta = consulta.where(Alerta.documento_id == documento_id)
        with self.bd.sesion() as s:
            return [self._aviso(a, vivas.get(a.documento_id)) for a in s.scalars(consulta)
                    if a.documento_id is None or a.documento_id in vivas]

    def _aviso(self, a: Alerta, f: Ficha | None) -> Aviso:
        titulares = ", ".join(n for _, n, rol in f.personas if rol == "titular") if f else ""
        return Aviso(a.id, a.fecha, a.concepto, a.persona or titulares, f, a.estado, a.origen, a.motivo, a.segura,
                     self._antelacion(a), a.antelacion is not None, a.repetir_meses, a.notas, a.avisado)

    def resumen(self, hoy: date | None = None) -> dict[str, int]:
        activas = self.listar()
        confirmadas = [a for a in activas if a.estado == EstadoAlerta.CONFIRMADA]
        return {"vencidas": sum(a.dias(hoy) < 0 for a in confirmadas), "proximas": sum(0 <= a.dias(hoy) <= 30 for a in confirmadas),
                "por_confirmar": len(activas) - len(confirmadas)}

    def de_documento(self, documento_id: int) -> str:
        """Una línea para enseñar al seleccionar un documento."""
        partes = []
        for a in self.listar(documento_id=documento_id)[:2]:
            duda = " (por confirmar)" if a.estado == EstadoAlerta.PENDIENTE else ""
            partes.append(f"{'⚠ ' if a.dias() <= 30 else ''}{a.concepto}: {a.fecha:%d/%m/%Y}, {a.cuando()}{duda}")
        return " · ".join(partes)

    # --- detección --------------------------------------------------------------------
    @staticmethod
    def _firma(f: Ficha, metodo: str) -> str:
        d = f.doc
        partes = (detector.VERSION, d.sha256, metodo, d.tipo_documental or "", d.asunto or "", str(d.fecha_documento))
        return hashlib.sha256("\x1f".join(partes).encode()).hexdigest()

    def _guardar(self, s, f: Ficha, halladas: list[detector.Vencimiento], origen: str, vivas: dict[int, Ficha]) -> int:
        def titulares(x: Ficha | None) -> set[int]:
            return {p for p, _, rol in x.personas if rol == "titular"} if x else set()
        nuevas = 0
        previas = list(s.scalars(select(Alerta).where((Alerta.documento_id == f.id) | (Alerta.fecha.in_([v.fecha for v in halladas])))))
        for v in halladas:
            clave = v.clave or f"d|{f.id}"

            def mismo(p: Alerta) -> bool:
                """La misma fecha del mismo documento, aunque sea otra foto o la otra cara. Lo cancelado tampoco vuelve."""
                if p.fecha != v.fecha or p.documento_id == f.id:
                    return p.fecha == v.fecha
                mios, suyos = titulares(f), titulares(vivas.get(p.documento_id))
                if p.concepto != v.concepto or mios and suyos and mios != suyos:
                    return False  # unos gemelos pueden nacer y caducar el mismo día
                return p.clave == clave or detector.es_identidad(v.concepto) and bool(mios) and mios == suyos
            if (previa := next(filter(mismo, previas), None)):
                if v.segura and not previa.segura and previa.estado == EstadoAlerta.PENDIENTE:
                    previa.segura, previa.motivo, previa.clave = True, v.motivo, clave  # la otra foto lo aclara
                continue
            a = Alerta(documento_id=f.id, fecha=v.fecha, concepto=v.concepto, origen=origen, motivo=v.motivo, segura=v.segura,
                       clave=clave)
            s.add(a)
            previas.append(a)
            nuevas += 1
        return nuevas

    def detectar(self, progreso: Callable[[int, str], None] = lambda n, t: None,
                 cancelado: Callable[[], bool] = lambda: False) -> int:
        """Mira en local los documentos nuevos o cambiados. Devuelve cuántas propuestas nuevas hay."""
        with self._candado:  # se llama desde varias pantallas a la vez
            return self._detectar(progreso, cancelado)

    def _detectar(self, progreso, cancelado) -> int:
        vivas, nuevas = fichas(self.bd), 0
        with self.bd.sesion() as s:
            metodos = dict(s.execute(select(TextoExtraido.sha256, TextoExtraido.metodo)).all())
            hechas = dict(s.execute(select(VencimientoRevisado.documento_id, VencimientoRevisado.firma)).all())
        pendientes = [(f, firma) for f in vivas.values() if f.doc.sha256 in metodos
                      and hechas.get(f.id) != (firma := self._firma(f, metodos[f.doc.sha256]))]
        antiguas = self._con_version_posterior() if pendientes else set()
        for n in range(0, len(pendientes), LOTE):  # por grupos, para no bloquear la base de datos mientras se leen
            if cancelado():
                raise Cancelado(f"Búsqueda en pausa: {n} de {len(pendientes)}. Lo encontrado se conserva.")
            progreso(n, f"Buscando fechas: {n} de {len(pendientes)}")
            halladas = []
            with self.bd.sesion() as s:
                leidos = {x.sha256: x for x in s.scalars(select(TextoExtraido).where(
                    TextoExtraido.sha256.in_([f.doc.sha256 for f, _ in pendientes[n:n + LOTE]])))}
            for f, firma in pendientes[n:n + LOTE]:
                x = leidos.get(f.doc.sha256) if f.id not in antiguas else None
                halladas.append((f, firma, detector.detectar(x.texto, x.metodo, f.doc.tipo_documental, f.doc.asunto,
                                                             f.doc.fecha_documento) if x else []))
            with self.bd.sesion() as s:
                for f, firma, fechas in halladas:
                    if fechas:
                        nuevas += self._guardar(s, f, fechas, PROGRAMA, vivas)
                        s.flush()
                    fila = s.get(VencimientoRevisado, f.id) or VencimientoRevisado(documento_id=f.id, ia_sha="")
                    fila.firma = firma
                    s.add(fila)
        return nuevas

    def _con_version_posterior(self) -> set[int]:
        """Un DNI renovado ya no necesita aviso: manda la versión más reciente."""
        if self.relaciones is None:
            return set()
        return {v.a.id for v in self.relaciones.listar("CONFIRMADA") if v.tipo == "VERSION"}

    def identidad_sin_fecha(self) -> list[Ficha]:
        """Documentos de identidad de los que no se conoce la caducidad."""
        with self.bd.sesion() as s:
            con = set(s.scalars(select(Alerta.documento_id)))
            claves = {(c, p) for c, p in s.execute(select(Alerta.concepto, Alerta.documento_id))}
        vivas, antiguas = fichas(self.bd), self._con_version_posterior()
        # Otra foto del mismo documento, de la misma persona, ya tiene su aviso.
        cubiertos = {(c, frozenset(p for p, _, r in vivas[i].personas if r == "titular")) for c, i in claves if i in vivas}
        return [f for f in vivas.values() if detector.es_identidad(f.doc.tipo_documental) and f.id not in con and f.id not in antiguas
                and (detector._concepto(f.doc.tipo_documental, "", ""),
                     frozenset(p for p, _, r in f.personas if r == "titular")) not in cubiertos]

    # --- IA ---------------------------------------------------------------------------
    def _para_ia(self) -> tuple[list[tuple[Ficha, str]], int]:
        """([(ficha, mensaje)], excluidos). Solo documentos con texto que la IA no haya mirado todavía."""
        lista, fuera = [], 0
        with self.bd.sesion() as s:
            textos = dict(s.execute(select(TextoExtraido.sha256, TextoExtraido.texto)).all())
            hechos = dict(s.execute(select(VencimientoRevisado.documento_id, VencimientoRevisado.ia_sha)).all())
        for f in fichas(self.bd).values():
            contenido = textos.get(f.doc.sha256, "")
            # Con la caducidad ya verificada en la línea «<<<» no hace falta pagar otra lectura.
            if not contenido.strip() or hechos.get(f.id) == f.doc.sha256 or detector.lectura_mecanica(contenido):
                continue
            if self.bandeja.no_enviar(f.doc, contenido):
                fuera += 1
                continue
            lista.append((f, analizador.componer(f, contenido, self.config.ia_max_caracteres)))
        return lista, fuera

    def previsto_ia(self) -> tuple[list[str], int, float]:
        """(nombres que se enviarían, excluidos, coste máximo aproximado)."""
        lista, fuera = self._para_ia()
        return ([f.nombre for f, _ in lista], fuera,
                sum(self.ia.estimar(len(m) + len(analizador.INSTRUCCIONES)) for _, m in lista))

    def buscar_ia(self, progreso: Callable[[int, str], None] = lambda n, t: None,
                  cancelado: Callable[[], bool] = lambda: False) -> tuple[int, list[str]]:
        """(propuestas nuevas, problemas). Lo ya mirado no se vuelve a pagar aunque se interrumpa."""
        proveedor, (lista, _), nuevas, problemas = self.ia.proveedor(), self._para_ia(), 0, []
        vivas = fichas(self.bd)
        for n, (f, mensaje) in enumerate(lista, 1):
            if cancelado():
                raise Cancelado("Búsqueda en pausa. Las propuestas encontradas se conservan.")
            progreso(n, f"Buscando fechas con IA: {n} de {len(lista)}")
            try:
                datos = self.ia.consultar(proveedor, f.doc.sha256, analizador.INSTRUCCIONES, mensaje, analizador.ESQUEMA).datos
                with self.bd.sesion() as s:
                    nuevas += self._guardar(s, f, analizador.validar(datos, s.get(TextoExtraido, f.doc.sha256).texto), IA, vivas)
                    fila = s.get(VencimientoRevisado, f.id) or VencimientoRevisado(documento_id=f.id, firma="")
                    fila.ia_sha = f.doc.sha256
                    s.add(fila)
            except analizador.ErrorIA as e:
                if e.detener:
                    raise
                problemas.append(f"{f.nombre}: {e}")
        return nuevas, problemas

    # --- decisiones del usuario -------------------------------------------------------
    def guardar(self, alerta_id: int | None, *, fecha: date, concepto: str, persona: str = "", documento_id: int | None = None,
                antelacion: list[int] | None = None, repetir_meses: int = 0, notas: str = "") -> int:
        """Crea o corrige una alerta. Lo que escribe el usuario queda confirmado."""
        concepto = " ".join(concepto.split())
        if not concepto:
            raise ErrorGestor("Escribe qué vence.")
        if not date(2000, 1, 1) <= fecha <= date(2100, 1, 1):
            raise ErrorGestor("La fecha no es válida.")
        with self.bd.sesion() as s:
            a = s.get(Alerta, alerta_id) if alerta_id else Alerta(origen=USUARIO, documento_id=documento_id, motivo="La has escrito tú.")
            if a is None:
                raise ErrorGestor("Esa alerta ya no existe.")
            if alerta_id and a.fecha != fecha:
                a.motivo = f"Fecha corregida por ti; antes, {a.fecha:%d/%m/%Y}. {a.motivo}"[:1000]
            if (a.fecha, a.antelacion) != (fecha, antelacion):
                a.avisado = None
            a.fecha, a.concepto, a.persona, a.antelacion = fecha, concepto, " ".join(persona.split()), antelacion
            a.repetir_meses, a.notas, a.segura, a.estado = max(0, repetir_meses), notas.strip(), True, EstadoAlerta.CONFIRMADA
            s.add(a)
            s.flush()
            return a.id

    def _cambiar(self, ids: list[int], estado: str) -> None:
        with self.bd.sesion() as s:
            for i in ids:
                if (a := s.get(Alerta, i)):
                    a.estado, a.avisado = estado, None

    def confirmar(self, ids: list[int]) -> None:
        self._cambiar(ids, EstadoAlerta.CONFIRMADA)

    def cancelar(self, ids: list[int]) -> None:
        self._cambiar(ids, EstadoAlerta.CANCELADA)

    def reabrir(self, ids: list[int]) -> None:
        self._cambiar(ids, EstadoAlerta.PENDIENTE)

    def resolver(self, ids: list[int]) -> list[date]:
        """Devuelve las fechas de las siguientes, en las que se repiten."""
        siguientes = []
        with self.bd.sesion() as s:
            for i in ids:
                a = s.get(Alerta, i)
                if a is None or a.estado == EstadoAlerta.RESUELTA:
                    continue
                a.estado, a.avisado = EstadoAlerta.RESUELTA, None
                if a.repetir_meses:
                    n = 1
                    while (fecha := detector.sumar(a.fecha, a.repetir_meses * n, "meses")) <= date.today():
                        n += 1
                    s.add(Alerta(documento_id=a.documento_id, fecha=fecha, concepto=a.concepto, persona=a.persona, origen=a.origen,
                                 estado=EstadoAlerta.CONFIRMADA, motivo=f"Se repite cada {a.repetir_meses} meses.", segura=True,
                                 antelacion=a.antelacion, repetir_meses=a.repetir_meses, notas=a.notas, clave=a.clave))
                    siguientes.append(fecha)
        return siguientes

    # --- avisos -----------------------------------------------------------------------
    @staticmethod
    def _nivel(a: Aviso, hoy: date) -> int | None:
        dias = a.dias(hoy)
        return VENCIDA if dias < 0 else min((t for t in a.antelacion if t >= dias), default=None)

    def por_avisar(self, hoy: date | None = None) -> list[Aviso]:
        """Las confirmadas que han llegado a una de sus antelaciones y de las que aún no se ha avisado."""
        hoy = hoy or date.today()
        return [a for a in self.listar((EstadoAlerta.CONFIRMADA,))
                if (n := self._nivel(a, hoy)) is not None and (a.avisado is None or n < a.avisado)]

    def avisadas(self, avisos: list[Aviso], hoy: date | None = None) -> None:
        hoy = hoy or date.today()
        with self.bd.sesion() as s:
            for a in avisos:
                if (fila := s.get(Alerta, a.id)):
                    fila.avisado = self._nivel(a, hoy)
