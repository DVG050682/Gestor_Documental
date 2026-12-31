"""Relaciones y versiones: el programa y la IA proponen, el usuario decide. Los archivos no se tocan."""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from typing import Callable

from sqlalchemy import or_, select

from ..ai import relationship_analyzer as analizador
from ..database.models import (Descarte, Entrada, EstadoRelacion, Relacion, RevisionIA, TextoExtraido, TipoRelacion)
from ..documents import document_reader
from ..documents.catalog import Ficha, fichas
from ..documents.duplicate_detector import MIN_PALABRAS, DetectorDuplicados, palabras
from ..errors import Cancelado, ErrorGestor
from ..organization.library import normalizar

PROGRAMA, IA, USUARIO = "PROGRAMA", "IA", "USUARIO"
LOTE, CONTEXTO = 40, 100  # fichas nuevas y ya revisadas en cada consulta
MARCAS = re.compile(r"\b(?:v\d{1,2}|version \d+|version|rev\d*|revision|revisado|revisada|final|definitivo|definitiva|borrador|firmado|firmada|"
                    r"modificado|modificada|corregido|corregida|actualizado|actualizada|rectificado|rectificada|rectificativa|"
                    r"renovado|renovada|nuevo|nueva)\b")
PRIMERAS = re.compile(r"\b(?:borrador|v1|version 1)\b")
RECTIFICA = re.compile(r"\b(?:rectificativa|rectificada|sustituye|deja sin efecto|anula y)\b")
# Un código solo cuenta si el documento dice de qué es: «póliza nº 12345», «expediente 45/2024».
CODIGO = re.compile(r"(?i)\b(expediente|p[oó]liza|contrato|factura|pedido|bastidor|cups|referencia catastral|siniestro|solicitud|"
                    r"presupuesto|referencia|certificado|tr[aá]mite)\b([^\d\n]{0,25}?)\b([A-Z]{0,6}[-/]?\d[A-Z0-9/._-]{2,28}[A-Z0-9])\b")
AJENO = re.compile(r"(?i)\b(?:tel|tfno|tel[eé]fono|fax|fecha|importe|total|euros|c\.?p|dni|nie|nif|pasaporte|p[aá]gina|ley|decreto|art)\b")
MATRICULA = re.compile(r"\b(\d{4})[ -]?([BCDFGHJKLMNPRSTVWXYZ]{3})\b")
IDENTIDAD = re.compile(r"\d{8}[A-Z]|[XYZ]\d{7}[A-Z]")
FECHA = re.compile(r"(?:\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}|\d{4}[/.-]\d{1,2}[/.-]\d{1,2})")


@dataclass
class Vinculo:
    id: int
    a: Ficha
    b: Ficha
    tipo: str
    estado: str
    origen: str
    motivo: str

    def otro(self, documento_id: int) -> Ficha:
        return self.b if self.a.id == documento_id else self.a

    def papel(self, documento_id: int) -> str:
        """Qué es el otro documento respecto a este."""
        if self.tipo == TipoRelacion.RELACION:
            return "Relacionado"
        return "Versión posterior" if self.a.id == documento_id else "Versión anterior"


def _identidad(codigo: str) -> bool:
    """¿Es un DNI o NIE? Se mira la letra de control: hay pólizas y contratos con la misma forma."""
    if not IDENTIDAD.fullmatch(codigo):
        return False
    numero = int(codigo[:-1].translate(str.maketrans("XYZ", "012")))
    return codigo[-1] == "TRWAGMYFPDXBNJZSQVHLCKE"[numero % 23]


def codigos(texto: str) -> dict[str, str]:
    """{código: cómo se llama} de números de póliza, expediente, matrícula… que identifican un asunto."""
    salida: dict[str, str] = {}
    for m in CODIGO.finditer(texto):
        crudo = m[3]
        limpio = re.sub(r"[^A-Z0-9]", "", crudo.upper())
        if (len(limpio) >= 5 and sum(c.isdigit() for c in limpio) >= 4 and not FECHA.fullmatch(crudo)
                and not _identidad(limpio) and not AJENO.search(m[2])):
            salida.setdefault(limpio, f"{m[1].lower()} {crudo}")
    if re.search(r"(?i)matr[ií]cula|veh[ií]culo|autom[oó]vil", texto):
        for m in MATRICULA.finditer(texto):
            salida[m[1] + m[2]] = f"matrícula {m[1]} {m[2]}"
    return salida


class GestorRelaciones:
    def __init__(self, bd, config, ia, bandeja):
        self.bd, self.config, self.ia, self.bandeja = bd, config, ia, bandeja
        self._codigos: dict[tuple[str, str], dict[str, str]] = {}

    # --- consultas --------------------------------------------------------------------
    def listar(self, estado: str | None = None, documento_id: int | None = None) -> list[Vinculo]:
        """Sin las rechazadas ni las de documentos que ya no están en la biblioteca."""
        vivas = fichas(self.bd)
        consulta = select(Relacion).where(Relacion.estado != EstadoRelacion.RECHAZADA).order_by(Relacion.id.desc())
        if estado:
            consulta = consulta.where(Relacion.estado == estado)
        if documento_id is not None:
            consulta = consulta.where(or_(Relacion.a_id == documento_id, Relacion.b_id == documento_id))
        with self.bd.sesion() as s:
            return [Vinculo(r.id, vivas[r.a_id], vivas[r.b_id], r.tipo, r.estado, r.origen, r.motivo)
                    for r in s.scalars(consulta) if r.a_id in vivas and r.b_id in vivas]

    def ultima_version(self, documento_id: int) -> Ficha | None:
        """La más reciente siguiendo solo versiones confirmadas; None si ya es la última."""
        siguiente = {v.a.id: v.b for v in reversed(self.listar(EstadoRelacion.CONFIRMADA)) if v.tipo == TipoRelacion.VERSION}
        actual, ultima, vistos = documento_id, None, {documento_id}
        while actual in siguiente and siguiente[actual].id not in vistos:
            ultima = siguiente[actual]
            actual = ultima.id
            vistos.add(actual)
        return ultima

    def resumen(self, documento_id: int) -> str:
        """Una línea para enseñar al seleccionar un documento."""
        vinculos = self.listar(documento_id=documento_id)
        partes = []
        if (ultima := self.ultima_version(documento_id)):
            partes.append(f"⚠ Hay una versión más reciente: {ultima.nombre}")
        if vinculos:
            dudosos = sum(v.estado == EstadoRelacion.PROPUESTA for v in vinculos)
            partes.append(f"Documentos relacionados: {len(vinculos)}" + (f" ({dudosos} por revisar)" if dudosos else ""))
        return " · ".join(partes)

    # --- propuestas locales -----------------------------------------------------------
    def _proponer(self, parejas: list[tuple[int, int, str, str]], origen: str) -> int:
        with self.bd.sesion() as s:
            conocidas = {frozenset(p) for p in s.execute(select(Relacion.a_id, Relacion.b_id))}
            nuevas = 0
            for a, b, tipo, motivo in parejas:
                if a != b and frozenset((a, b)) not in conocidas:
                    conocidas.add(frozenset((a, b)))
                    s.add(Relacion(a_id=a, b_id=b, tipo=tipo, origen=origen, motivo=motivo))
                    nuevas += 1
        return nuevas

    def _leidos(self) -> dict[str, tuple[str, str]]:
        with self.bd.sesion() as s:
            return {t: (m, x) for t, m, x in s.execute(select(TextoExtraido.sha256, TextoExtraido.metodo, TextoExtraido.texto))}

    def _codigos_de(self, sha: str, leidos: dict) -> dict[str, str]:
        metodo, contenido = leidos.get(sha, ("", ""))
        if (sha, metodo) not in self._codigos:
            self._codigos[sha, metodo] = codigos(contenido)
        return self._codigos[sha, metodo]

    @staticmethod
    def _orden(f: Ficha):
        return f.doc.fecha_documento or f.doc.incorporado.date(), f.id

    def buscar_local(self) -> int:
        """Sin coste: códigos compartidos y nombres que indican otra versión. Devuelve cuántas propuestas nuevas hay."""
        vivas, leidos = fichas(self.bd), self._leidos()
        parejas = self._versiones_por_nombre(vivas, leidos)
        por_codigo: dict[str, list[Ficha]] = defaultdict(list)
        rotulo: dict[str, str] = {}
        for f in vivas.values():
            for codigo, nombre in self._codigos_de(f.doc.sha256, leidos).items():
                por_codigo[codigo].append(f)
                rotulo.setdefault(codigo, nombre)
        for codigo, lista in por_codigo.items():
            lista = sorted({f.doc.sha256: f for f in lista}.values(), key=self._orden)
            # Si son muchos se enlaza cada uno con el siguiente, no todos con todos.
            for a, b in combinations(lista, 2) if len(lista) <= 4 else zip(lista, lista[1:]):
                habla = normalizar(f"{b.nombre} {b.doc.tipo_documental or ''} {b.doc.asunto or ''}")
                version = RECTIFICA.search(habla) and "factura" in rotulo[codigo]
                parejas.append((a.id, b.id, TipoRelacion.VERSION if version else TipoRelacion.RELACION,
                                f"Los dos mencionan: {rotulo[codigo]}"))
        return self._proponer(parejas, PROGRAMA)

    def _versiones_por_nombre(self, vivas: dict[int, Ficha], leidos: dict) -> list[tuple[int, int, str, str]]:
        """«Contrato borrador» y «Contrato firmado», siempre que además el contenido se parezca."""
        grupos = defaultdict(list)
        for f in vivas.values():
            nombre = normalizar(f.nombre.rpartition(".")[0])
            base = " ".join(MARCAS.sub(" ", nombre).split())
            if len(base) > 4:
                grupos[base, tuple(sorted(p for p, _, rol in f.personas if rol == "titular"))].append((f, nombre != base, nombre))
        salida = []
        for lista in grupos.values():
            # Sin fechas distintas manda el nombre: un borrador va antes que lo firmado.
            lista.sort(key=lambda x: (bool(x[0].doc.fecha_documento) and x[0].doc.fecha_documento.toordinal() or 0,
                                      not PRIMERAS.search(x[2]), x[1], x[2]))
            for (a, marca_a, _), (b, marca_b, _) in zip(lista, lista[1:]):
                if not (marca_a or marca_b) or a.doc.sha256 == b.doc.sha256:
                    continue
                x, y = (palabras(leidos.get(f.doc.sha256, ("", ""))[1]) for f in (a, b))
                if min(len(x), len(y)) >= MIN_PALABRAS and len(x & y) / len(x | y) < 0.5:
                    continue
                salida.append((a.id, b.id, TipoRelacion.VERSION, "Tienen casi el mismo nombre y uno indica que es otra versión"))
        return salida

    def de_entrada(self, entrada_id: int) -> str:
        """Frase para la ficha de la bandeja: documentos de la biblioteca con un código en común."""
        with self.bd.sesion() as s:
            e = s.get(Entrada, entrada_id)
        leidos = self._leidos() if e else {}
        propios = self._codigos_de(e.sha256, leidos) if e else {}
        if not propios:
            return ""
        partes = []
        for f in fichas(self.bd).values():
            comunes = propios.keys() & self._codigos_de(f.doc.sha256, leidos).keys()
            if comunes and f.doc.sha256 != e.sha256:
                partes.append(f"«{f.nombre}» ({propios[sorted(comunes)[0]]})")
        resto = f" y {len(partes) - 3} más" if len(partes) > 3 else ""
        return f"Puede estar relacionado con {', '.join(partes[:3])}{resto}." if partes else ""

    # --- propuestas de la IA ----------------------------------------------------------
    def _para_ia(self) -> tuple[list[Ficha], list[Ficha], int]:
        """(sin revisar, ya revisados, excluidos o sin comprobar)."""
        leidos = self._leidos()
        with self.bd.sesion() as s:
            hechos = set(s.scalars(select(RevisionIA.documento_id)))
        nuevos, revisados, fuera = [], [], 0
        for f in sorted(fichas(self.bd).values(), key=self._orden):
            # Un término prohibido puede estar en el texto: si no se ha leído, no se puede asegurar que no esté.
            sin_comprobar = (self.config.ia_exclusiones.strip() and f.doc.sha256 not in leidos
                             and Path(f.nombre).suffix.lower() in document_reader.LEGIBLES)
            if sin_comprobar or self.bandeja.no_enviar(f.doc, leidos.get(f.doc.sha256, ("", ""))[1]):
                fuera += 1
            elif f.doc.tipo_documental or f.doc.asunto:
                (revisados if f.id in hechos else nuevos).append(f)
        return nuevos, revisados, fuera

    def _lotes(self) -> tuple[list[tuple[list[Ficha], list[Ficha]]], int]:
        nuevos, revisados, fuera = self._para_ia()
        lotes = []
        for i in range(0, len(nuevos), LOTE):
            grupo, otros = nuevos[i:i + LOTE], revisados + nuevos[:i]
            if len(otros) > CONTEXTO:  # los que más tienen en común con el grupo
                rasgos = Counter(r for f in grupo for r in self._rasgos(f))
                otros = sorted(otros, key=lambda f: -sum(rasgos[r] for r in self._rasgos(f)))[:CONTEXTO]
            lotes.append((grupo, otros))
        return lotes, fuera

    @staticmethod
    def _rasgos(f: Ficha) -> set[str]:
        return ({f"p{p}" for p, _, _ in f.personas} | {f"o{normalizar(f.doc.organismo or '')}", f"c{f.carpeta}"}
                | {p for p in normalizar(f.doc.asunto or "").split() if len(p) > 3})

    def previsto_ia(self) -> tuple[int, int, float]:
        """(documentos por revisar, excluidos, coste máximo aproximado)."""
        lotes, fuera = self._lotes()
        return (sum(len(g) for g, _ in lotes), fuera,
                sum(self.ia.estimar(len(analizador.componer(*x)) + len(analizador.INSTRUCCIONES)) for x in lotes))

    def buscar_ia(self, progreso: Callable[[int, str], None] = lambda n, t: None,
                  cancelado: Callable[[], bool] = lambda: False) -> int:
        """Envía solo las fichas, no el contenido. Lo ya revisado no se repite aunque se interrumpa."""
        proveedor, (lotes, _), total = self.ia.proveedor(), self._lotes(), 0
        for n, (grupo, otros) in enumerate(lotes, 1):
            if cancelado():
                raise Cancelado("Búsqueda en pausa. Las propuestas encontradas se conservan.")
            progreso(n, f"Buscando relaciones: consulta {n} de {len(lotes)}")
            r = self.ia.consultar(proveedor, "", analizador.INSTRUCCIONES, analizador.componer(grupo, otros), analizador.ESQUEMA)
            ids = {f.id for f in grupo}
            total += self._proponer(analizador.validar(r.datos, ids, ids | {f.id for f in otros}), IA)
            with self.bd.sesion() as s:
                for i in ids:
                    s.merge(RevisionIA(documento_id=i))
        return total

    # --- decisiones del usuario -------------------------------------------------------
    @staticmethod
    def _comprobar_ciclo(s, a: int, b: int) -> None:
        """Que «b es posterior a a» no contradiga otras versiones ya confirmadas."""
        siguientes = defaultdict(set)
        for x, y in s.execute(select(Relacion.a_id, Relacion.b_id).where(
                Relacion.tipo == TipoRelacion.VERSION, Relacion.estado == EstadoRelacion.CONFIRMADA)):
            siguientes[x].add(y)
        pendientes, vistos = [b], set()
        while pendientes:
            x = pendientes.pop()
            if x == a:
                raise ErrorGestor("Eso contradice otra versión ya confirmada: el orden quedaría en círculo.")
            if x not in vistos:
                vistos.add(x)
                pendientes += siguientes[x]

    def _aceptar(self, s, r: Relacion) -> None:
        if r.tipo == TipoRelacion.VERSION:
            self._comprobar_ciclo(s, r.a_id, r.b_id)
        r.estado = EstadoRelacion.CONFIRMADA
        # Ya se sabe qué son el uno del otro: deja de avisarse como posible duplicado.
        vivas = fichas(self.bd)
        if r.a_id in vivas and r.b_id in vivas and vivas[r.a_id].doc.sha256 != vivas[r.b_id].doc.sha256:
            s.merge(Descarte(clave=DetectorDuplicados.clave(vivas[r.a_id].doc.sha256, vivas[r.b_id].doc.sha256)))
        s.flush()

    def confirmar(self, ids: list[int]) -> None:
        with self.bd.sesion() as s:
            for i in ids:
                self._aceptar(s, s.get(Relacion, i))

    def rechazar(self, ids: list[int]) -> None:
        with self.bd.sesion() as s:
            for i in ids:
                s.get(Relacion, i).estado = EstadoRelacion.RECHAZADA

    def corregir(self, relacion_id: int, tipo: str, invertir: bool = False) -> None:
        """Cambia qué son el uno del otro y lo confirma."""
        with self.bd.sesion() as s:
            r = s.get(Relacion, relacion_id)
            r.estado = EstadoRelacion.PROPUESTA  # para no chocar consigo misma al comprobar el orden
            r.tipo = tipo
            if invertir:
                r.a_id, r.b_id = r.b_id, r.a_id
            s.flush()
            self._aceptar(s, r)

    def vincular(self, a: int, b: int, tipo: str) -> None:
        """Relación hecha a mano; en VERSION, `b` es la posterior."""
        if a == b:
            raise ErrorGestor("Un documento no se puede relacionar consigo mismo.")
        with self.bd.sesion() as s:
            r = s.scalar(select(Relacion).where(or_((Relacion.a_id == a) & (Relacion.b_id == b),
                                                    (Relacion.a_id == b) & (Relacion.b_id == a))))
            if r is None:
                r = Relacion(motivo="Enlazados a mano")
                s.add(r)
            r.a_id, r.b_id, r.tipo, r.origen, r.estado = a, b, tipo, USUARIO, EstadoRelacion.PROPUESTA
            s.flush()
            self._aceptar(s, r)
