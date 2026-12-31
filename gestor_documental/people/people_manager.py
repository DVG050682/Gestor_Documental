"""Personas: propuestas automáticas, identidad, alias, uniones y separaciones."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database.database import BaseDatos
from ..database.models import (Documento, DocumentoPersona, EstadoDoc, EstadoPersona, Persona, PersonaAlias,
                               PersonaRelacion)
from ..errors import ErrorGestor
from ..organization.library import normalizar

TITULAR, RELACIONADA = "titular", "relacionada"


def palabras_nombre(nombre: str) -> frozenset[str]:
    """Sin orden: «GARCÍA RUIZ, ANA» y «Ana García Ruiz» son el mismo nombre."""
    return frozenset(normalizar(nombre).split()) - {"de", "del", "la", "las", "los", "y", "don", "dona", "d", "sr", "sra"}


class GestorPersonas:
    def __init__(self, bd: BaseDatos):
        self.bd = bd

    # --- identidad --------------------------------------------------------------------
    def _nombres(self, s: Session) -> dict[int, set[frozenset[str]]]:
        nombres = {p.id: {palabras_nombre(p.nombre)} for p in s.scalars(
            select(Persona).where(Persona.estado != EstadoPersona.FUSIONADA))}
        for a in s.scalars(select(PersonaAlias)):
            if a.persona_id in nombres:
                nombres[a.persona_id].add(palabras_nombre(a.alias))
        return nombres

    def resolver(self, s: Session, nombre: str) -> Persona:
        """La persona con ese nombre si no hay duda; si la hay, una propuesta nueva que lo indica."""
        nombre = " ".join(nombre.split())
        palabras = palabras_nombre(nombre)
        if not palabras:
            raise ErrorGestor(f"«{nombre}» no es un nombre de persona válido.")
        nombres = self._nombres(s)
        iguales = [i for i, variantes in nombres.items() if palabras in variantes]
        if len(iguales) == 1:
            return s.get(Persona, iguales[0])
        parecidas = iguales or [i for i, variantes in nombres.items()
                                if any(v and (palabras <= v or v <= palabras) for v in variantes)]
        nueva = Persona(nombre=nombre, similar_a_id=parecidas[0] if parecidas else None)
        s.add(nueva)
        s.flush()
        return nueva

    def vincular(self, s: Session, documento_id: int, personas: list[dict]) -> None:
        for p in personas:
            persona = self.resolver(s, p["nombre"])
            enlace = s.get(DocumentoPersona, (documento_id, persona.id))
            if enlace is None:
                s.add(DocumentoPersona(documento_id=documento_id, persona_id=persona.id, rol=p["rol"]))
                s.flush()
            elif p["rol"] == TITULAR:
                enlace.rol = TITULAR

    def reemplazar(self, s: Session, documento_id: int, personas: list[dict]) -> None:
        """Deja en el documento exactamente estas personas; las que ya estaban conservan su identidad."""
        enlaces = list(s.scalars(select(DocumentoPersona).where(DocumentoPersona.documento_id == documento_id)))
        previas = {palabras_nombre(s.get(Persona, e.persona_id).nombre): e for e in enlaces}
        conservadas, nuevas = [], []
        for p in personas:
            enlace = previas.get(palabras_nombre(p["nombre"]))
            if enlace:
                enlace.rol = p["rol"]
                conservadas.append(enlace)
            else:
                nuevas.append(p)
        for enlace in enlaces:
            if enlace not in conservadas:
                s.delete(enlace)
        s.flush()
        self.vincular(s, documento_id, nuevas)

    def formas(self) -> list[tuple[str, str]]:
        """(nombre o alias, nombre principal) de todas las personas."""
        with self.bd.sesion() as s:
            personas = {p.id: p.nombre for p in s.scalars(select(Persona).where(
                Persona.estado != EstadoPersona.FUSIONADA))}
            alias = [(a.alias, personas[a.persona_id]) for a in s.scalars(select(PersonaAlias)) if a.persona_id in personas]
        return [(n, n) for n in personas.values()] + alias

    # --- consultas --------------------------------------------------------------------
    def listar(self) -> list[dict]:
        with self.bd.sesion() as s:
            personas = {p.id: p for p in s.scalars(select(Persona).where(
                Persona.estado != EstadoPersona.FUSIONADA).order_by(Persona.nombre))}
            totales = dict(s.execute(select(DocumentoPersona.persona_id, func.count()).join(
                Documento, Documento.id == DocumentoPersona.documento_id).where(
                Documento.estado == EstadoDoc.ACTIVO).group_by(DocumentoPersona.persona_id)).all())
            alias: dict[int, list[str]] = {}
            for a in s.scalars(select(PersonaAlias)):
                alias.setdefault(a.persona_id, []).append(a.alias)
            familia: dict[int, list[str]] = {}
            for r in s.scalars(select(PersonaRelacion)):
                if r.persona_id in personas and r.otra_id in personas:
                    familia.setdefault(r.persona_id, []).append(f"{r.tipo} de {personas[r.otra_id].nombre}")
                    familia.setdefault(r.otra_id, []).append(f"{personas[r.persona_id].nombre} es {r.tipo}")
        return [{"id": p.id, "nombre": p.nombre, "estado": p.estado, "documentos": totales.get(p.id, 0),
                 "alias": alias.get(p.id, []), "familia": familia.get(p.id, []),
                 "similar": personas[p.similar_a_id].nombre if p.similar_a_id in personas else ""}
                for p in personas.values()]

    def documentos(self, persona_id: int) -> list[tuple[Documento, str]]:
        with self.bd.sesion() as s:
            return [(d, rol) for d, rol in s.execute(
                select(Documento, DocumentoPersona.rol).join(DocumentoPersona, DocumentoPersona.documento_id == Documento.id)
                .where(DocumentoPersona.persona_id == persona_id, Documento.estado == EstadoDoc.ACTIVO)
                .order_by(func.coalesce(Documento.fecha_documento, func.date(Documento.incorporado)).desc()))]

    # --- acciones del usuario ---------------------------------------------------------
    @staticmethod
    def _viva(s: Session, persona_id: int) -> Persona:
        p = s.get(Persona, persona_id)
        if p is None or p.estado == EstadoPersona.FUSIONADA:
            raise ErrorGestor("Esa persona ya no existe. Actualiza la lista.")
        return p

    def _alias(self, s: Session, persona: Persona, texto: str) -> None:
        texto = " ".join(texto.split())
        if not palabras_nombre(texto):
            raise ErrorGestor("Escribe un nombre.")
        existentes = [persona.nombre, *s.scalars(select(PersonaAlias.alias).where(PersonaAlias.persona_id == persona.id))]
        if texto not in existentes:
            s.add(PersonaAlias(persona_id=persona.id, alias=texto))

    def crear(self, nombre: str) -> int:
        with self.bd.sesion() as s:
            if not palabras_nombre(nombre):
                raise ErrorGestor("Escribe un nombre.")
            p = Persona(nombre=" ".join(nombre.split()), estado=EstadoPersona.CONFIRMADA)
            s.add(p)
            s.flush()
            return p.id

    def confirmar(self, persona_id: int) -> None:
        with self.bd.sesion() as s:
            p = self._viva(s, persona_id)
            p.estado, p.similar_a_id = EstadoPersona.CONFIRMADA, None

    def renombrar(self, persona_id: int, nombre: str) -> None:
        """El nombre anterior queda como alias para seguir reconociéndolo."""
        with self.bd.sesion() as s:
            p = self._viva(s, persona_id)
            nombre = " ".join(nombre.split())
            if not palabras_nombre(nombre):
                raise ErrorGestor("Escribe un nombre.")
            if nombre != p.nombre:
                self._alias_previo(s, p)
                p.nombre = nombre

    @staticmethod
    def _alias_previo(s: Session, p: Persona) -> None:
        if not s.scalar(select(PersonaAlias.id).where(PersonaAlias.persona_id == p.id, PersonaAlias.alias == p.nombre)):
            s.add(PersonaAlias(persona_id=p.id, alias=p.nombre))

    def anadir_alias(self, persona_id: int, alias: str) -> None:
        with self.bd.sesion() as s:
            self._alias(s, self._viva(s, persona_id), alias)

    def unir(self, absorbida_id: int, destino_id: int) -> None:
        if absorbida_id == destino_id:
            raise ErrorGestor("Elige dos personas distintas.")
        with self.bd.sesion() as s:
            absorbida, destino = self._viva(s, absorbida_id), self._viva(s, destino_id)
            for enlace in list(s.scalars(select(DocumentoPersona).where(DocumentoPersona.persona_id == absorbida_id))):
                otro = s.get(DocumentoPersona, (enlace.documento_id, destino_id))
                if otro is None:
                    s.add(DocumentoPersona(documento_id=enlace.documento_id, persona_id=destino_id, rol=enlace.rol))
                elif enlace.rol == TITULAR:
                    otro.rol = TITULAR
                s.delete(enlace)
            for alias in list(s.scalars(select(PersonaAlias.alias).where(PersonaAlias.persona_id == absorbida_id))):
                self._alias(s, destino, alias)
            self._alias(s, destino, absorbida.nombre)
            for r in list(s.scalars(select(PersonaRelacion))):
                r.persona_id = destino_id if r.persona_id == absorbida_id else r.persona_id
                r.otra_id = destino_id if r.otra_id == absorbida_id else r.otra_id
                if r.persona_id == r.otra_id:
                    s.delete(r)
            for p in s.scalars(select(Persona).where(Persona.similar_a_id == absorbida_id)):
                p.similar_a_id = None if p.id == destino_id else destino_id
            absorbida.estado, absorbida.fusionada_en_id = EstadoPersona.FUSIONADA, destino_id
            destino.estado, destino.similar_a_id = EstadoPersona.CONFIRMADA, None

    def separar(self, persona_id: int, documentos: list[int], nombre: str) -> int:
        """Pasa los documentos elegidos a una persona nueva, aunque se llame igual."""
        if not documentos:
            raise ErrorGestor("Selecciona los documentos que pertenecen a la otra persona.")
        nueva_id = self.crear(nombre)
        with self.bd.sesion() as s:
            for doc_id in documentos:
                enlace = s.get(DocumentoPersona, (doc_id, persona_id))
                if enlace:
                    s.add(DocumentoPersona(documento_id=doc_id, persona_id=nueva_id, rol=enlace.rol))
                    s.delete(enlace)
        return nueva_id

    def cambiar_rol(self, persona_id: int, documento_id: int) -> None:
        with self.bd.sesion() as s:
            enlace = s.get(DocumentoPersona, (documento_id, persona_id))
            if enlace:
                enlace.rol = RELACIONADA if enlace.rol == TITULAR else TITULAR

    def relacionar(self, persona_id: int, otra_id: int, tipo: str) -> None:
        """«persona» es `tipo` de «otra» (por ejemplo, madre)."""
        tipo = " ".join(tipo.split()).lower()
        if persona_id == otra_id or not tipo:
            raise ErrorGestor("Elige dos personas distintas y el parentesco.")
        with self.bd.sesion() as s:
            self._viva(s, persona_id), self._viva(s, otra_id)
            previa = s.scalar(select(PersonaRelacion).where(PersonaRelacion.persona_id == persona_id,
                                                            PersonaRelacion.otra_id == otra_id))
            if previa:
                previa.tipo = tipo
            else:
                s.add(PersonaRelacion(persona_id=persona_id, otra_id=otra_id, tipo=tipo))
