"""Reorganización controlada: plan, simulación, copia de seguridad, ejecución por lote y vuelta atrás.

El plan se guarda en la base de datos antes de mover nada, así que un corte a mitad permite continuar o deshacer.
"""
from __future__ import annotations

import os
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from sqlalchemy import select

from ..database.models import (Descarte, Documento, DocumentoPersona, EstadoDoc, EstadoElemento, EstadoOp, EstadoPlan,
                               Operacion, Persona, Plan, PlanElemento, TipoOp)
from ..errors import Cancelado, ErrorGestor, ErrorOperacion
from ..security.recovery_manager import ResultadoLote
from . import coherence
from .files import MAX_RUTA, coincide, hash_archivo, nombre_libre, validar_nombre
from .library import CARPETAS_BASE, PENDIENTE, PREFIJO, normalizar

NADA: Callable[[int, str], None] = lambda n, t: None


@dataclass
class Movimiento:
    documento_id: int
    origen: str  # ruta lógica actual
    carpeta: str
    nombre: str
    motivo: str
    marcado: bool = True
    problema: str = ""  # impide moverlo
    aviso: str = ""

    @property
    def carpeta_actual(self) -> str:
        return self.origen[len(PREFIJO):].rpartition("/")[0]

    @property
    def nombre_actual(self) -> str:
        return self.origen.rpartition("/")[2]

    @property
    def clave(self) -> str:
        return f"reorganizar|{self.documento_id}|{self.carpeta}/{self.nombre}"


@dataclass
class EstadoReorganizacion:
    id: int
    lote_id: int
    estado: str
    creado: datetime
    hechos: int
    total: int


class Reorganizador:
    def __init__(self, bd, config, tx, recuperacion, copias, personas):
        self.bd, self.config, self.tx, self.bib = bd, config, tx, tx.bib
        self.recuperacion, self.copias, self.personas = recuperacion, copias, personas

    # --- plan -------------------------------------------------------------------------
    def _documentos(self) -> dict[int, tuple[Documento, list[dict]]]:
        with self.bd.sesion() as s:
            docs = {d.id: (d, []) for d in s.scalars(select(Documento).where(Documento.estado == EstadoDoc.ACTIVO))}
            for doc_id, nombre, rol in s.execute(select(DocumentoPersona.documento_id, Persona.nombre, DocumentoPersona.rol)
                                                 .join(Persona, Persona.id == DocumentoPersona.persona_id)):
                if doc_id in docs:
                    docs[doc_id][1].append({"nombre": nombre, "rol": rol})
        return docs

    def proponer(self, progreso=NADA, cancelado: Callable[[], bool] = lambda: False) -> list[Movimiento]:
        """Mejoras según las reglas de la bandeja: carpetas repetidas, documentos dispersos y nombres sin sentido."""
        self.recuperacion.sincronizar(progreso)
        docs = self._documentos()
        fusion = self._carpetas_equivalentes(Counter(self._carpeta(d) for d, _ in docs.values()))
        familia = self.bib.raiz / coherence.FAMILIA
        propuestas = {}
        for i, (d, personas) in docs.items():
            carpeta = fusion.get(self._carpeta(d), self._carpeta(d))
            propuestas[i] = (Path(d.ruta).name, {
                "tipo_documental": d.tipo_documental, "asunto": d.asunto, "organismo": d.organismo, "personas": personas,
                "fecha_documento": d.fecha_documento.isoformat() if d.fecha_documento else None,
                "carpeta": carpeta, "carpeta_ia": carpeta, "confianza": "media"})
        revisadas = coherence.unificar(propuestas, [], self.config.nombre_titular, self.personas.formas(),
                                       sorted(x.name for x in familia.iterdir() if x.is_dir()) if familia.is_dir() else [])
        with self.bd.sesion() as s:
            descartados = set(s.scalars(select(Descarte.clave)))
        plan = []
        for i, (d, _) in docs.items():
            p, actual = revisadas[i], self._carpeta(d)
            carpeta, motivos = p["carpeta"], []
            if carpeta == PENDIENTE:  # no saber dónde va no es motivo para sacarlo de donde está
                carpeta = propuestas[i][1]["carpeta"]
            elif "/" in carpeta:
                carpeta = self._real(carpeta)
            if carpeta != propuestas[i][1]["carpeta"]:
                motivos.append(p.get("nota", "").split(" La IA había")[0].removeprefix("Carpeta unificada: ").rstrip("."))
            elif carpeta != actual:
                motivos.append("hay dos carpetas con nombres equivalentes")
            nombre = coherence.nombre_final(Path(d.ruta).name, p)
            if nombre != Path(d.ruta).name:
                motivos.append("el nombre actual no describe el documento")
            m = Movimiento(i, d.ruta, carpeta, nombre, "; ".join(motivos).capitalize(), not p.get("revisar"))
            if motivos and m.clave not in descartados:
                plan.append(m)
        return self.simular(sorted(plan, key=lambda m: (m.carpeta, m.nombre.casefold())), progreso, cancelado)

    def mover_carpeta(self, origen: str, destino: str, progreso=NADA,
                      cancelado: Callable[[], bool] = lambda: False) -> list[Movimiento]:
        """Plan para renombrar una carpeta, cambiarla de sitio o unirla con otra."""
        origen = origen.strip("/")
        if not (self.bib.raiz / origen).is_dir():
            raise ErrorGestor(f"No existe la carpeta {origen}.")
        destino = self._real(destino)
        if destino.casefold() == origen.casefold():
            raise ErrorGestor("El destino es la misma carpeta.")
        if f"{destino}/".casefold().startswith(f"{origen}/".casefold()):
            raise ErrorGestor("Una carpeta no se puede mover dentro de sí misma.")
        self.recuperacion.sincronizar(progreso)
        plan = []
        for i, (d, _) in self._documentos().items():
            actual = self._carpeta(d)
            if f"{actual}/".startswith(f"{origen}/"):
                plan.append(Movimiento(i, d.ruta, destino + actual[len(origen):], Path(d.ruta).name,
                                       f"Carpeta {origen} → {destino}"))
        if not plan:
            raise ErrorGestor("Esa carpeta no contiene documentos.")
        return self.simular(sorted(plan, key=lambda m: (m.carpeta, m.nombre)), progreso, cancelado)

    @staticmethod
    def _carpeta(d: Documento) -> str:
        return d.ruta[len(PREFIJO):].rpartition("/")[0]

    def _real(self, carpeta: str) -> str:
        return self.bib.carpeta(carpeta).relative_to(self.bib.raiz).as_posix()

    def _carpetas_equivalentes(self, ocupacion: Counter) -> dict[str, str]:
        """{carpeta: la equivalente que se conserva}, por ejemplo «Médicos» y «medicos»."""
        def documentos(c: str) -> int:
            return sum(n for x, n in ocupacion.items() if f"{x}/".startswith(f"{c}/"))
        final: dict[str, str] = {}
        elegida: dict[tuple[str, str], str] = {}
        for c in sorted(self.bib.carpetas(), key=lambda c: (c.count("/"), c not in CARPETAS_BASE, -documentos(c), c)):
            padre, _, nombre = c.rpartition("/")
            padre = final.get(padre, padre)
            propia = f"{padre}/{nombre}" if padre else nombre
            final[c] = elegida.setdefault((padre, normalizar(nombre) or nombre), propia)
        return {c: f for c, f in final.items() if c != f}

    def descartar(self, movimientos: list[Movimiento]) -> None:
        with self.bd.sesion() as s:
            for m in movimientos:
                s.merge(Descarte(clave=m.clave))

    # --- simulación -------------------------------------------------------------------
    def simular(self, plan: list[Movimiento], progreso=NADA,
                cancelado: Callable[[], bool] = lambda: False) -> list[Movimiento]:
        """Comprueba cada movimiento sin mover nada: archivo intacto y libre, y destino válido."""
        self.bib.comprobar()
        ocupados: set[str] = set()
        with self.bd.sesion() as s:
            registrados = {i: (r, h) for i, r, h in s.execute(select(Documento.id, Documento.ruta, Documento.sha256).where(
                Documento.id.in_([m.documento_id for m in plan]), Documento.estado == EstadoDoc.ACTIVO))}
        for n, m in enumerate(plan, 1):
            if cancelado():
                raise Cancelado("Comprobación cancelada. No se ha movido nada.")
            progreso(n, f"Comprobando {n} de {len(plan)}: {m.nombre_actual}")
            m.problema = m.aviso = ""
            try:
                ruta, sha = registrados.get(m.documento_id, ("", ""))
                if ruta != m.origen:
                    raise ErrorOperacion("El documento ya no está donde estaba")
                actual = self.bib.fisica(ruta)
                destino = self.bib.carpeta(m.carpeta) / validar_nombre(m.nombre)
                if destino == actual:
                    raise ErrorOperacion("Ya está en su sitio")
                if hash_archivo(actual) != sha:
                    raise ErrorOperacion("El archivo ha cambiado; acéptalo antes con «Actualizar» en el Explorador")
                os.rename(actual, actual)  # no hace nada, pero falla si otro programa lo tiene abierto
                libre, k = destino, 2
                while os.path.lexists(libre) or str(libre).casefold() in ocupados:
                    libre = destino.with_name(f"{destino.stem} ({k}){destino.suffix}")
                    k += 1
                if len(str(libre)) > MAX_RUTA:
                    raise ErrorOperacion("La ruta nueva sería demasiado larga para Windows")
                ocupados.add(str(libre).casefold())
                if libre != destino:
                    m.aviso = f"Se guardará como «{libre.name}»: ese nombre ya existe"
            except FileNotFoundError:
                m.problema = "El archivo no está en el disco"
            except PermissionError:
                m.problema = "Está abierto en otro programa"
            except (ErrorGestor, OSError) as e:
                m.problema = str(e)
        return plan

    def previsto(self, plan: list[Movimiento]) -> list[tuple[str, int, int]]:
        """(carpeta, documentos ahora, documentos después) de las que cambian."""
        ahora_ = Counter(self._carpeta(d) for d, _ in self._documentos().values())
        despues = Counter(ahora_)
        for m in plan:
            if m.marcado and not m.problema:
                despues[m.carpeta_actual] -= 1
                despues[m.carpeta] += 1
        return [(c, ahora_[c], despues[c]) for c in sorted(set(ahora_) | set(despues)) if ahora_[c] != despues[c]]

    # --- ejecución --------------------------------------------------------------------
    def ejecutar(self, plan: list[Movimiento], quitar_vacias: bool = True, progreso=NADA,
                 cancelado: Callable[[], bool] = lambda: False) -> ResultadoLote:
        elegidos = [m for m in plan if m.marcado and not m.problema]
        if not elegidos:
            raise ErrorGestor("No hay ningún movimiento marcado que se pueda hacer.")
        if self.a_medias():
            raise ErrorGestor("Hay una reorganización sin terminar. Continúala, deshazla o ciérrala antes.")
        self.copias.crear("antes-de-reorganizar")
        lote = self.tx.crear_lote(f"Reorganizar {len(elegidos)} documentos")
        with self.bd.sesion() as s:
            fila = Plan(lote_id=lote, quitar_vacias=quitar_vacias)
            s.add(fila)
            s.flush()
            s.add_all(PlanElemento(plan_id=fila.id, documento_id=m.documento_id, origen=m.origen, motivo=m.motivo,
                                   destino=f"{PREFIJO}{m.carpeta}/{m.nombre}") for m in elegidos)
            plan_id = fila.id
        self.tx._punto("plan_guardado")
        return self.continuar(plan_id, progreso, cancelado)

    def continuar(self, plan_id: int, progreso=NADA, cancelado: Callable[[], bool] = lambda: False) -> ResultadoLote:
        with self.bd.sesion() as s:
            plan = s.get(Plan, plan_id)
            elementos = list(s.scalars(select(PlanElemento).where(PlanElemento.plan_id == plan_id).order_by(PlanElemento.id)))
            # Lo que se movió justo antes de un corte está en el historial aunque el plan no llegara a anotarlo.
            movidos = set(s.scalars(select(Operacion.documento_id).where(
                Operacion.lote_id == plan.lote_id, Operacion.tipo == TipoOp.MOVIMIENTO,
                Operacion.estado == EstadoOp.COMPLETADA)))
        resultado = ResultadoLote()
        for n, e in enumerate(elementos, 1):
            if e.estado != EstadoElemento.PENDIENTE:
                continue
            if cancelado():
                raise Cancelado(f"Reorganización en pausa: {n - 1} de {len(elementos)}. Puedes continuarla o deshacerla.")
            progreso(n, f"Moviendo {n} de {len(elementos)}: {Path(e.origen).name}")
            if e.documento_id not in movidos:
                try:
                    self._mover(e, plan.lote_id)
                except (ErrorGestor, OSError) as error:
                    resultado.errores.append(f"{Path(e.origen).name}: {error}")
                    self._anotar(e.id, EstadoElemento.ERROR, str(error))
                    continue
            self.tx._punto("elemento_movido")
            self._anotar(e.id, EstadoElemento.HECHO, "Correcto")
        progreso(len(elementos), "Verificando el resultado…")
        with self.bd.sesion() as s:
            hechos = [(d.id, d.ruta, d.sha256) for d in s.scalars(select(Documento).join(
                PlanElemento, PlanElemento.documento_id == Documento.id).where(
                PlanElemento.plan_id == plan_id, PlanElemento.estado == EstadoElemento.HECHO))]
        for doc_id, ruta, sha in hechos:
            if coincide(self.bib.fisica(ruta), sha):
                resultado.correctas.append(doc_id)
            else:
                resultado.errores.append(f"{Path(ruta).name}: no se ha podido verificar en su nueva ubicación")
        if plan.quitar_vacias:
            self._quitar_vacias({e.origen for e in elementos}, plan.lote_id)
        self._cerrar(plan_id, EstadoPlan.COMPLETADO)
        return resultado

    def _mover(self, e: PlanElemento, lote_id: int) -> None:
        with self.bd.sesion() as s:
            d = s.get(Documento, e.documento_id)
        if d.estado != EstadoDoc.ACTIVO or d.ruta != e.origen:
            raise ErrorOperacion("ha cambiado de sitio desde que se hizo el plan; no se ha movido")
        actual, destino = self.bib.fisica(e.origen), self.bib.fisica(e.destino)
        if actual.is_file() and hash_archivo(actual) != d.sha256:
            raise ErrorOperacion("ha cambiado desde que se hizo el plan; no se ha movido")
        self.tx.ejecutar(TipoOp.MOVIMIENTO, actual, nombre_libre(destino), documento_id=d.id, lote_id=lote_id,
                         sha_esperado=d.sha256, motivo=f"Reorganización: {e.motivo}")

    def _quitar_vacias(self, origenes: set[str], lote_id: int) -> None:
        """Retira solo las carpetas que este plan ha dejado vacías; nunca las principales."""
        candidatas = set()
        for ruta in origenes:
            carpeta = self.bib.fisica(ruta).parent
            while carpeta != self.bib.raiz and carpeta.relative_to(self.bib.raiz).as_posix() not in CARPETAS_BASE:
                candidatas.add(carpeta)
                carpeta = carpeta.parent
        for carpeta in sorted(candidatas, key=lambda c: -len(c.parts)):
            try:
                if carpeta.is_dir() and not any(carpeta.iterdir()):
                    self.tx.retirar_carpeta_vacia(carpeta, lote_id)
            except (ErrorGestor, OSError):
                continue  # abierta en otra ventana: que quede vacía no perjudica

    def _anotar(self, elemento_id: int, estado: str, resultado: str) -> None:
        with self.bd.sesion() as s:
            e = s.get(PlanElemento, elemento_id)
            e.estado, e.resultado = estado, resultado

    def _cerrar(self, plan_id: int, estado: str) -> None:
        with self.bd.sesion() as s:
            s.get(Plan, plan_id).estado = estado

    # --- seguimiento ------------------------------------------------------------------
    def ultimo(self) -> EstadoReorganizacion | None:
        with self.bd.sesion() as s:
            p = s.scalar(select(Plan).order_by(Plan.id.desc()).limit(1))
            if p is None:
                return None
            estados = list(s.scalars(select(PlanElemento.estado).where(PlanElemento.plan_id == p.id)))
            return EstadoReorganizacion(p.id, p.lote_id, p.estado, p.creado, estados.count(EstadoElemento.HECHO), len(estados))

    def a_medias(self) -> EstadoReorganizacion | None:
        ultimo = self.ultimo()
        return ultimo if ultimo and ultimo.estado == EstadoPlan.EN_CURSO else None

    def cerrar(self, plan_id: int) -> None:
        """Deja lo ya movido como está y olvida el resto."""
        self._cerrar(plan_id, EstadoPlan.CERRADO)

    def revertir(self, plan_id: int) -> ResultadoLote:
        with self.bd.sesion() as s:
            plan = s.get(Plan, plan_id)
            hay = s.scalar(select(Operacion.id).where(
                Operacion.lote_id == plan.lote_id, Operacion.estado == EstadoOp.COMPLETADA,
                Operacion.tipo.in_(TipoOp.REVERSIBLES)).limit(1))
        resultado = self.recuperacion.deshacer_lote(plan.lote_id) if hay else ResultadoLote()
        if not resultado.errores:
            self._cerrar(plan_id, EstadoPlan.REVERTIDO)
        return resultado
