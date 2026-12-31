"""Cronología: documentos por su fecha real. Los que no la tienen se enseñan aparte, nunca con otra fecha."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from ..documents.catalog import Ficha, fichas
from ..organization.library import normalizar


@dataclass(frozen=True)
class Filtro:
    persona: int | None = None
    categoria: str = ""
    tipo: str = ""
    organismo: str = ""
    asunto: str = ""  # palabras del asunto, el nombre o el resumen
    desde: date | None = None
    hasta: date | None = None


class Cronologia:
    def __init__(self, bd):
        self.bd = bd

    def consultar(self, filtro: Filtro = Filtro(), recientes_primero: bool = True) -> tuple[list[tuple[int, list[Ficha]]], list[Ficha]]:
        """([(año, documentos)], documentos sin fecha). Con un periodo elegido, los sin fecha no se incluyen."""
        def contiene(valor: str | None, buscado: str) -> bool:
            return normalizar(buscado) in normalizar(valor or "")
        fechados, sin_fecha = [], []
        for f in fichas(self.bd).values():
            d = f.doc
            if (filtro.persona and filtro.persona not in {p for p, _, _ in f.personas}
                    or filtro.categoria and f.categoria != filtro.categoria
                    or filtro.tipo and not contiene(d.tipo_documental, filtro.tipo)
                    or filtro.organismo and not contiene(d.organismo, filtro.organismo)):
                continue
            hablan = normalizar(f"{f.nombre} {d.asunto or ''} {d.resumen or ''}")
            if not all(p in hablan for p in normalizar(filtro.asunto).split()):
                continue
            if not d.fecha_documento:
                sin_fecha.append(f)
            elif (filtro.desde or date.min) <= d.fecha_documento <= (filtro.hasta or date.max):
                fechados.append(f)
        fechados.sort(key=lambda f: (f.doc.fecha_documento, f.id), reverse=recientes_primero)
        sin_fecha.sort(key=lambda f: (f.doc.incorporado, f.id), reverse=recientes_primero)
        anios: dict[int, list[Ficha]] = {}
        for f in fechados:
            anios.setdefault(f.doc.fecha_documento.year, []).append(f)
        return list(anios.items()), [] if filtro.desde or filtro.hasta else sin_fecha

    def opciones(self) -> dict[str, list]:
        """Valores que existen, para los desplegables."""
        todas = list(fichas(self.bd).values())
        return {"personas": sorted({(n, p) for f in todas for p, n, _ in f.personas}),
                "categorias": sorted({f.categoria for f in todas}),
                "tipos": sorted({f.doc.tipo_documental for f in todas if f.doc.tipo_documental}, key=str.casefold),
                "organismos": sorted({f.doc.organismo for f in todas if f.doc.organismo}, key=str.casefold)}
