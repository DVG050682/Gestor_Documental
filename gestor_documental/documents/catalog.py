"""Vista de solo lectura de los documentos de la biblioteca con sus personas."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import select

from ..database.models import Documento, DocumentoPersona, EstadoDoc, Persona, PersonaAlias
from ..organization.library import PREFIJO


@dataclass(frozen=True)
class Ficha:
    doc: Documento
    personas: tuple[tuple[int, str, str], ...] = ()  # (id, nombre, papel)
    alias: tuple[str, ...] = ()

    @property
    def id(self) -> int:
        return self.doc.id

    @property
    def nombre(self) -> str:
        return self.doc.ruta.rpartition("/")[2]

    @property
    def sha256(self) -> str:
        return self.doc.sha256

    @property
    def carpeta(self) -> str:
        return self.doc.ruta[len(PREFIJO):].rpartition("/")[0]

    @property
    def categoria(self) -> str:
        return self.carpeta.partition("/")[0]

    @property
    def nombres(self) -> str:
        return ", ".join(n for _, n, _ in self.personas)


def fichas(bd) -> dict[int, Ficha]:
    with bd.sesion() as s:
        personas, alias = defaultdict(list), defaultdict(list)
        for persona_id, forma in s.execute(select(PersonaAlias.persona_id, PersonaAlias.alias)):
            alias[persona_id].append(forma)
        for doc_id, persona_id, nombre, rol in s.execute(
                select(DocumentoPersona.documento_id, Persona.id, Persona.nombre, DocumentoPersona.rol).join(
                    Persona, Persona.id == DocumentoPersona.persona_id).order_by(DocumentoPersona.rol.desc(), Persona.nombre)):
            personas[doc_id].append((persona_id, nombre, rol))
        return {d.id: Ficha(d, tuple(personas[d.id]), tuple(a for p, _, _ in personas[d.id] for a in alias[p]))
                for d in s.scalars(select(Documento).where(Documento.estado == EstadoDoc.ACTIVO))}
