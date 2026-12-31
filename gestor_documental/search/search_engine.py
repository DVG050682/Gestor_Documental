"""Buscador local: índice FTS5, datos de la ficha y motivo de cada coincidencia."""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from datetime import date
from threading import RLock
from typing import Callable

from sqlalchemy import select, text

from ..database.models import EstadoPersona, Persona, PersonaAlias, TextoExtraido
from ..documents import document_reader
from ..documents.catalog import Ficha, fichas
from ..errors import Cancelado, ErrorGestor
from ..organization.library import normalizar
from .natural_language_search import ANTIGUO, RELEVANCIA, Concepto, Interpretacion, interpretar

DATOS = ("nombre", "carpeta", "tipo", "organismo", "asunto", "personas")
CONTENIDO = ("resumen", "texto")
ROTULOS = {"nombre": "nombre", "carpeta": "carpeta", "tipo": "tipo", "organismo": "organismo", "asunto": "asunto",
           "personas": "personas"}
VERSION = "1"  # cambiarla obliga a rehacer el índice


@dataclass
class Resultado:
    ficha: Ficha
    motivo: str
    completo: bool  # la ficha cumple todo; si no, alguna coincidencia es solo del contenido


@dataclass
class Busqueda:
    interpretacion: Interpretacion
    resultados: list[Resultado]
    avisos: list[str]


class Buscador:
    def __init__(self, bd, bib, personas):
        self.bd, self.bib, self.personas = bd, bib, personas
        self._candado = RLock()
        self.alertas = None  # se conecta después, para las búsquedas de lo que vence

    # --- índice -----------------------------------------------------------------------
    @staticmethod
    def _campos(f: Ficha) -> dict[str, str]:
        separado = re.sub(r"(?<=[a-zñáéíóú])(?=[A-ZÑÁÉÍÓÚ])|(?<=\w)(?=DNI|NIE)|_", " ", f.nombre)  # «MarioDNI» → «Mario DNI»
        return {"nombre": f.nombre if separado == f.nombre else f"{f.nombre} {separado}",
                "carpeta": f.carpeta.replace("/", " "), "tipo": f.doc.tipo_documental or "",
                "organismo": f.doc.organismo or "", "asunto": f.doc.asunto or "",
                "personas": " ; ".join([n for _, n, _ in f.personas] + list(f.alias)), "resumen": f.doc.resumen or ""}

    def actualizar(self) -> dict[int, Ficha]:
        """Pone al día solo lo que haya cambiado. Devuelve las fichas vigentes."""
        with self._candado:
            actuales = fichas(self.bd)
            with self.bd.sesion() as s:
                metodos = dict(s.execute(select(TextoExtraido.sha256, TextoExtraido.metodo)).all())
                guardadas = dict(s.execute(text("SELECT rowid, firma FROM busqueda")).all())
                for viejo in guardadas.keys() - actuales.keys():
                    s.execute(text("DELETE FROM busqueda WHERE rowid = :i"), {"i": viejo})
                for i, f in actuales.items():
                    campos = self._campos(f)
                    firma = hashlib.sha256("\x1f".join((VERSION, f.doc.sha256, metodos.get(f.doc.sha256, ""),
                                                        *campos.values())).encode()).hexdigest()
                    if guardadas.get(i) == firma:
                        continue
                    leido = s.get(TextoExtraido, f.doc.sha256)
                    s.execute(text("DELETE FROM busqueda WHERE rowid = :i"), {"i": i})
                    s.execute(text("INSERT INTO busqueda (rowid, nombre, carpeta, tipo, organismo, asunto, personas, resumen, "
                                   "texto, firma) VALUES (:i, :nombre, :carpeta, :tipo, :organismo, :asunto, :personas, "
                                   ":resumen, :texto, :firma)"),
                              {"i": i, **campos, "texto": leido.texto if leido else "", "firma": firma})
            return actuales

    def sin_leer(self) -> list[Ficha]:
        """Documentos de los que solo se conoce la ficha, porque nunca se ha leído su contenido."""
        actuales = fichas(self.bd)
        with self.bd.sesion() as s:
            leidos = set(s.scalars(select(TextoExtraido.sha256)))
        return [f for f in actuales.values() if f.doc.sha256 not in leidos
                and "." + f.nombre.rpartition(".")[2].lower() in document_reader.LEGIBLES]

    def leer_pendientes(self, progreso: Callable[[int, str], None] = lambda n, t: None,
                        cancelado: Callable[[], bool] = lambda: False) -> tuple[int, list[str]]:
        """Lee en local lo que falte. Devuelve (leídos, problemas)."""
        pendientes, problemas = self.sin_leer(), []
        for n, f in enumerate(pendientes, 1):
            if cancelado():
                raise Cancelado(f"Lectura en pausa: {n - 1} de {len(pendientes)}. Lo leído se conserva.")
            progreso(n, f"Leyendo {n} de {len(pendientes)}: {f.nombre}")
            try:
                lectura = document_reader.leer(self.bib.fisica(f.doc.ruta))
                with self.bd.sesion() as s:
                    s.merge(TextoExtraido(sha256=f.doc.sha256, texto=lectura.texto, metodo=lectura.metodo, aviso=lectura.aviso))
            except (ErrorGestor, OSError) as e:
                problemas.append(f"{f.nombre}: {e}")
        self.actualizar()
        return len(pendientes) - len(problemas), problemas

    # --- búsqueda ---------------------------------------------------------------------
    def nombres(self) -> list[tuple[int, str]]:
        with self.bd.sesion() as s:
            personas = [(i, n) for i, n in s.execute(select(Persona.id, Persona.nombre).where(
                Persona.estado != EstadoPersona.FUSIONADA))]
            vivas = {i for i, _ in personas}
            return personas + [(i, a) for i, a in s.execute(select(PersonaAlias.persona_id, PersonaAlias.alias)) if i in vivas]

    def buscar(self, frase: str, hoy: date | None = None) -> Busqueda:
        return self.ejecutar(interpretar(frase, self.nombres(), hoy))

    def ejecutar(self, consulta: Interpretacion) -> Busqueda:
        with self._candado:
            actuales, avisos = self.actualizar(), []
            validas, sin_fecha = dict(actuales), 0
            if consulta.desde or consulta.hasta:
                desde, hasta = consulta.desde or date.min, consulta.hasta or date.max
                validas = {i: f for i, f in actuales.items() if f.doc.fecha_documento and desde <= f.doc.fecha_documento <= hasta}
            vencen = {}
            if consulta.por_vencer and self.alertas:
                for a in reversed(self.alertas.listar()):
                    if a.ficha and a.dias() <= 90:
                        vencen[a.ficha.id] = (f"{a.concepto}: {a.fecha:%d/%m/%Y}, {a.cuando()}"
                                              + (" (por confirmar)" if a.estado == "PENDIENTE" else ""))
                actuales = {i: f for i, f in actuales.items() if i in vencen}
                validas = {i: f for i, f in validas.items() if i in vencen}
                avisos.append("Solo salen los que tienen una fecha en «Alertas y vencimientos».")
            with self.bd.sesion() as s:
                aciertos = [self._aciertos(s, c, actuales) for c in consulta.conceptos]
                if any(not a for a in aciertos):  # quizá se ha escrito solo el principio de la palabra
                    aciertos = [a or self._aciertos(s, c, actuales, True) for a, c in zip(aciertos, consulta.conceptos)]
                todos = [i for i in actuales if all(i in a for a in aciertos)]
                ids = [i for i in todos if i in validas]
                sin_fecha = sum(i not in validas and not actuales[i].doc.fecha_documento for i in todos)
                if not ids and len(aciertos) > 1:
                    cuantos = {i: sum(i in a for a in aciertos) for i in validas}
                    maximo = max(cuantos.values(), default=0)
                    if maximo:
                        ids = [i for i, n in cuantos.items() if n == maximo]
                        avisos.append("Ningún documento cumple todo lo que has escrito. Estos cumplen una parte.")
                if sin_fecha:
                    avisos.append(f"{sin_fecha} documentos coinciden, pero no tienen fecha y no se han incluido."
                                  if sin_fecha > 1 else "1 documento coincide, pero no tiene fecha y no se ha incluido.")
                ordenados = self._ordenar(ids, consulta, aciertos, actuales)
                resultados = [Resultado(actuales[i], vencen.get(i) or (self._motivo(s, i, consulta, aciertos, actuales) if n < 300 else ""),
                                        self._nivel(i, aciertos) == 0) for n, i in enumerate(ordenados)]
        return Busqueda(consulta, resultados, avisos)

    @staticmethod
    def _expresion(formas: set[str], campos: tuple[str, ...], prefijo: bool = False) -> str:
        # `normalizar` solo deja letras y números, así que aquí no puede colarse sintaxis de FTS5.
        limpias = sorted(filter(None, map(normalizar, formas)))
        return f"{{{' '.join(campos)}}} : (" + " OR ".join(f'"{f}"{"*" if prefijo and len(f) > 2 else ""}' for f in limpias) + ")"

    def _aciertos(self, s, c: Concepto, actuales: dict[int, Ficha], prefijo: bool = False) -> dict[int, float]:
        """{documento: puntos}. Vale más lo que dice la ficha que una mención dentro del texto."""
        puntos: dict[int, float] = {}
        for formas_, campos, valor in ((c.formas, DATOS, 4.0), (c.equivalentes, DATOS, 3.0), (c.formas, CONTENIDO, 1.5),
                                       (c.equivalentes, CONTENIDO, 1.0)):
            if any(map(normalizar, formas_)):
                for (i,) in s.execute(text("SELECT rowid FROM busqueda WHERE busqueda MATCH :q"),
                                      {"q": self._expresion(formas_, campos, prefijo)}):
                    puntos[i] = max(valor, puntos.get(i, 0))
        for i, f in actuales.items() if c.personas else ():
            if any(p in c.personas for p, _, _ in f.personas):
                puntos[i] = 5.0
        return {i: p for i, p in puntos.items() if i in actuales}

    @staticmethod
    def _nivel(i: int, aciertos: list[dict[int, float]]) -> int:
        return 0 if all(a.get(i, 0) >= 3 for a in aciertos) else 1

    def _ordenar(self, ids, consulta: Interpretacion, aciertos, actuales) -> list[int]:
        def fecha(i: int) -> int:
            d = actuales[i].doc.fecha_documento
            return d.toordinal() if d else 0

        def clave(i: int):
            puntos = sum(a.get(i, 0) for a in aciertos)
            if consulta.orden == RELEVANCIA:
                return -puntos, -fecha(i), i
            dia = fecha(i) if consulta.orden == ANTIGUO else -fecha(i)
            return self._nivel(i, aciertos), not fecha(i), dia, -puntos, i
        return sorted(ids, key=clave)

    def _motivo(self, s, i: int, consulta: Interpretacion, aciertos, actuales) -> str:
        f, partes = actuales[i], []
        campos = self._campos(f)
        for c, a in zip(consulta.conceptos, aciertos):
            valor = a.get(i, 0)
            if not valor:
                partes.append(f"no aparece «{c.palabra}»")
            elif valor == 5:
                partes.append("; ".join(f"{n} ({rol})" for p, n, rol in f.personas if p in c.personas))
            elif valor >= 3:
                buscadas = c.formas if valor == 4 else c.equivalentes
                donde = next((k for k in ("tipo", "asunto", "nombre", "organismo", "personas", "carpeta")
                              if any(f" {normalizar(x)}" in f" {normalizar(campos[k])}" for x in buscadas if normalizar(x))), None)
                valor_campo = {"nombre": f.nombre, "carpeta": f.carpeta}.get(donde, campos.get(donde, ""))
                partes.append(f"{ROTULOS[donde]}: {valor_campo}" if donde else f"«{c.palabra}» en la ficha")
            else:
                buscadas = c.formas if valor == 1.5 else c.equivalentes
                trozo = None
                for prefijo in (False, True):
                    trozo = trozo or s.scalar(text("SELECT snippet(busqueda, -1, '[', ']', '…', 12) FROM busqueda "
                                                   "WHERE busqueda MATCH :q AND rowid = :i"),
                                              {"q": self._expresion(buscadas, CONTENIDO, prefijo), "i": i})
                partes.append(f"en el texto: «{' '.join((trozo or '').split())}»")
        return " · ".join(dict.fromkeys(partes)) or (f"fecha: {f.doc.fecha_documento:%d/%m/%Y}" if f.doc.fecha_documento else
                                                    "está en la biblioteca")
