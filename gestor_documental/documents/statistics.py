"""Recuentos de la biblioteca para la pantalla de inicio."""
from __future__ import annotations

from collections import defaultdict
from datetime import timezone

from sqlalchemy import select

from ..database.models import ConsultaIA
from .catalog import Ficha, fichas

SIN = "(sin dato)"
REPARTOS = {
    "Carpeta principal": lambda f: [f.categoria or "(raíz)"],
    "Tipo de documento": lambda f: [f.doc.tipo_documental or SIN],
    "Organismo o empresa": lambda f: [f.doc.organismo or SIN],
    "Persona": lambda f: [n for _, n, _ in f.personas] or [SIN],
    "Año del documento": lambda f: [str(f.doc.fecha_documento.year) if f.doc.fecha_documento else SIN],
}


def repartir(bd, por: str) -> list[tuple[str, int, int]]:
    """[(nombre, documentos, bytes)], de más a menos. Un documento de dos personas cuenta en las dos."""
    cuenta: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    regla = REPARTOS[por]
    f: Ficha
    for f in fichas(bd).values():
        for nombre in regla(f):
            cuenta[nombre][0] += 1
            cuenta[nombre][1] += f.doc.tamano
    return sorted(((n, *c) for n, c in cuenta.items()), key=lambda x: (x[0] == SIN, -x[1], x[0]))


def gasto_ia(bd) -> list[tuple[str, int, float]]:
    """[(mes, consultas, USD)], del más reciente al más antiguo."""
    meses: dict[str, list] = defaultdict(lambda: [0, 0.0])
    with bd.sesion() as s:
        for creada, coste in s.execute(select(ConsultaIA.creada, ConsultaIA.coste)):
            mes = f"{creada.replace(tzinfo=timezone.utc).astimezone():%Y-%m}"
            meses[mes][0] += 1
            meses[mes][1] += coste
    return [(m, *meses[m]) for m in sorted(meses, reverse=True)]
