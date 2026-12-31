"""Copia completa de los documentos en otra carpeta, normalmente en un disco externo.

Son archivos normales, con las mismas carpetas que la biblioteca. De la copia nunca se borra nada: lo que ya no está en la
biblioteca, o ha cambiado, se aparta en «Retirados».
"""
from __future__ import annotations

import json
import logging
import os
import shutil
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from threading import Lock
from typing import Callable, Iterator

from sqlalchemy import select

from ..config import escribir_atomico
from ..database.models import Documento, EstadoDoc
from ..errors import Cancelado, ErrorGestor
from ..organization.files import (MAX_RUTA, borrar_archivo, coincide, copiar_a_disco, hash_archivo, nombre_libre,
                                  renombrar_sin_sobrescribir, se_solapan)
from ..organization.library import INTERNA, SUFIJO_PARCIAL, _error_recorrido, es_auxiliar

log = logging.getLogger(__name__)
CARPETA, DOCUMENTOS, RETIRADOS, INDICE = "Copia del gestor documental", "Documentos", "Retirados", "Indice"
MANIFIESTO = "copia.json"
INDICES = 10
HOLGURA = 50 * 1024 * 1024


@dataclass
class ResultadoCopia:
    copiados: int = 0
    sin_cambios: int = 0
    recolocados: int = 0
    retirados: int = 0
    problemas: list[str] = field(default_factory=list)


class CopiaDocumentos:
    def __init__(self, servicios):
        self.srv, self.config = servicios, servicios.config
        self._candado = Lock()

    # --- estado -----------------------------------------------------------------------
    @property
    def raiz(self) -> Path | None:
        return Path(self.config.carpeta_copia_documentos) / CARPETA if self.config.carpeta_copia_documentos else None

    def elegir(self, carpeta: Path | None) -> None:
        if carpeta:
            if not carpeta.is_dir():
                raise ErrorGestor(f"No existe la carpeta {carpeta}")
            for otra, nombre in ((self.srv.biblioteca.raiz, "la biblioteca"), (Path(self.config.carpeta_origen), "la carpeta de origen"),
                                 (self.srv.datos, "los datos internos del programa")):
                if se_solapan(carpeta / CARPETA, otra):
                    raise ErrorGestor(f"La copia no puede estar dentro de {nombre}, ni al revés. Elige otra carpeta, mejor en otro disco.")
        self.config.carpeta_copia_documentos = str(carpeta) if carpeta else ""
        self.config.guardar()

    def _manifiesto(self) -> dict:
        try:
            datos = json.loads((self.raiz / MANIFIESTO).read_text("utf-8"))
            if not isinstance(datos["archivos"], dict):
                raise ValueError
            return datos
        except FileNotFoundError:
            return {"biblioteca": self.srv.biblioteca.id, "terminada": None, "archivos": {}}
        except (ValueError, KeyError, TypeError):
            # Sin la lista no se pierde nada: se vuelve a comparar cada archivo por su contenido.
            return {"biblioteca": self.srv.biblioteca.id, "terminada": None, "archivos": {}}

    def disponible(self) -> bool:
        return bool(self.raiz) and self.raiz.parent.is_dir()

    def ultima(self) -> datetime | None:
        if not self.disponible():
            return None
        try:
            return datetime.fromisoformat(self._manifiesto()["terminada"])
        except (TypeError, ValueError, KeyError, OSError):
            return None

    def toca(self) -> bool:
        if not self.disponible() or not self.config.dias_entre_copias_documentos:
            return False
        ultima = self.ultima()
        return ultima is None or datetime.now() - ultima > timedelta(days=self.config.dias_entre_copias_documentos)

    def aviso(self) -> str:
        """Si hace demasiado que no se copia, para enseñarlo al abrir."""
        if not self.raiz or not self.config.dias_entre_copias_documentos:
            return ""
        if not self.disponible():
            return f"No se encuentra la carpeta de la copia de los documentos ({self.raiz.parent}). ¿Está conectado el disco?"
        return ""

    # --- copiar -----------------------------------------------------------------------
    def _inventario(self) -> dict[str, tuple[int, int]]:
        raiz, salida = self.srv.biblioteca.raiz, {}
        for ruta in self._recorrer(raiz):
            if not es_auxiliar(ruta.name):
                info = ruta.stat()
                salida[ruta.relative_to(raiz).as_posix()] = info.st_size, info.st_mtime_ns
        return salida

    @staticmethod
    def _recorrer(raiz: Path) -> Iterator[Path]:
        """Los archivos, sin la carpeta interna: lo que está en la papelera ya no es de la biblioteca."""
        for base, dirs, nombres in os.walk(raiz, onerror=_error_recorrido):
            if INTERNA in dirs:
                dirs.remove(INTERNA)
            yield from (Path(base) / n for n in nombres)

    def _guardar(self, m: dict) -> None:
        escribir_atomico(self.raiz / MANIFIESTO, json.dumps(m, ensure_ascii=False))

    def copiar(self, progreso: Callable[[int, str], None] = lambda n, t: None,
               cancelado: Callable[[], bool] = lambda: False) -> ResultadoCopia:
        """Copia solo lo nuevo o cambiado y comprueba cada archivo. Se puede interrumpir: la siguiente vez sigue."""
        if not self.raiz:
            raise ErrorGestor("Elige antes la carpeta donde guardar la copia.")
        if not self.disponible():
            raise ErrorGestor(f"No se encuentra {self.raiz.parent}. ¿Está conectado el disco?")
        if not self._candado.acquire(blocking=False):
            raise ErrorGestor("Ya se está haciendo una copia de los documentos.")
        try:
            return self._copiar(progreso, cancelado)
        finally:
            self._candado.release()

    def _copiar(self, progreso, cancelado) -> ResultadoCopia:
        bib, r = self.srv.biblioteca, ResultadoCopia()
        bib.comprobar()  # con el disco de la biblioteca desconectado no se puede confundir «no está» con «se ha borrado»
        m = self._manifiesto()
        if m.get("biblioteca") != bib.id:
            raise ErrorGestor(f"En {self.raiz} hay una copia de otra biblioteca. Elige otra carpeta.")
        destino, apartado = self.raiz / DOCUMENTOS, self.raiz / RETIRADOS / f"{datetime.now():%Y-%m-%d %H%M%S}"
        destino.mkdir(parents=True, exist_ok=True)
        actual, archivos = self._inventario(), m["archivos"]
        en_copia = {p.relative_to(destino).as_posix(): p for p in self._recorrer(destino)}
        for ruta in [x for x in en_copia if x.endswith(SUFIJO_PARCIAL)]:  # restos de una copia interrumpida
            borrar_archivo(en_copia.pop(ruta))

        def igual(ruta: str) -> bool:
            anotado = archivos.get(ruta)
            return bool(anotado) and ruta in en_copia and anotado[:2] == list(actual[ruta]) and en_copia[ruta].stat().st_size == anotado[0]
        pendientes = [x for x in actual if not igual(x)]
        r.sin_cambios = len(actual) - len(pendientes)
        falta = sum(actual[x][0] for x in pendientes)
        if shutil.disk_usage(self.raiz).free < falta + HOLGURA:
            raise ErrorGestor(f"No hay espacio suficiente en {self.raiz.parent}: hacen falta {(falta + HOLGURA) // 1024**2} MB.")
        # Lo que se ha movido dentro de la biblioteca se recoloca en la copia, sin volver a copiarlo.
        sobrantes = defaultdict(list)
        for ruta in en_copia:
            if ruta not in actual and ruta in archivos:
                sobrantes[archivos[ruta][2]].append(ruta)

        def apartar(ruta: str) -> None:
            nuevo = apartado / ruta
            if len(str(nuevo)) > MAX_RUTA:
                nuevo = apartado / Path(ruta).name[-80:]
            nuevo.parent.mkdir(parents=True, exist_ok=True)
            renombrar_sin_sobrescribir(en_copia.pop(ruta), nombre_libre(nuevo))
            archivos.pop(ruta, None)
            r.retirados += 1

        try:
            for n, ruta in enumerate(pendientes, 1):
                if cancelado():
                    raise Cancelado(f"Copia en pausa: {n - 1} de {len(pendientes)}. Lo copiado se conserva.")
                progreso(n, f"Copiando documentos: {n} de {len(pendientes)} · {Path(ruta).name}")
                origen, final = bib.raiz / ruta, destino / ruta
                try:
                    if len(str(final)) + len(SUFIJO_PARCIAL) > MAX_RUTA:
                        raise ErrorGestor("la ruta sería demasiado larga")
                    sha = hash_archivo(origen)
                    if not (ruta in en_copia and coincide(en_copia[ruta], sha)):
                        if ruta in en_copia:
                            apartar(ruta)
                        final.parent.mkdir(parents=True, exist_ok=True)
                        vieja = next((x for x in sobrantes.get(sha, ()) if coincide(en_copia[x], sha)), None)
                        if vieja:
                            sobrantes[sha].remove(vieja)
                            renombrar_sin_sobrescribir(en_copia.pop(vieja), final)
                            archivos.pop(vieja, None)
                            r.recolocados += 1
                        else:
                            parcial = final.with_name(final.name + SUFIJO_PARCIAL)
                            copiar_a_disco(origen, parcial)
                            if hash_archivo(parcial) != sha:
                                borrar_archivo(parcial)
                                raise ErrorGestor("la copia no coincide con el original")
                            renombrar_sin_sobrescribir(parcial, final)
                            r.copiados += 1
                        en_copia[ruta] = final
                    else:
                        r.sin_cambios += 1
                    archivos[ruta] = [*actual[ruta], sha]
                except (OSError, ErrorGestor) as e:
                    if not self.raiz.parent.is_dir():
                        raise ErrorGestor("Se ha desconectado el disco de la copia. Lo ya copiado se conserva.") from e
                    r.problemas.append(f"{ruta}: {e}")
                if n % 50 == 0:
                    self._guardar(m)
            bib.comprobar()  # sigue conectada: lo que falta, falta de verdad
            fallidas = {x.split(":")[0] for x in r.problemas}
            for ruta in [x for x in en_copia if x not in actual and x not in fallidas]:
                apartar(ruta)
            self._copiar_indice()
            if not r.problemas:
                m["terminada"] = datetime.now().isoformat()
        finally:
            if self.raiz.is_dir():
                self._guardar(m)
        return r

    def _copiar_indice(self) -> None:
        # Con su identidad, «Documentos» sirve tal cual como biblioteca en otro ordenador.
        identidad = Path(INTERNA) / "biblioteca.json"
        escribir_atomico(self.raiz / DOCUMENTOS / identidad, (self.srv.biblioteca.raiz / identidad).read_text("utf-8"))
        carpeta = self.raiz / INDICE
        carpeta.mkdir(exist_ok=True)
        copia = self.srv.copias.crear("con-documentos")
        copiar_a_disco(copia, carpeta / copia.name)
        for vieja in sorted(carpeta.glob("copia-*-con-documentos.zip"), reverse=True)[INDICES:]:
            vieja.unlink(missing_ok=True)
        copia.unlink(missing_ok=True)  # ya está en el disco de la copia; las de la carpeta interna son otras

    # --- comprobar y recuperar --------------------------------------------------------
    def comprobar(self, progreso: Callable[[int, str], None] = lambda n, t: None,
                  cancelado: Callable[[], bool] = lambda: False) -> tuple[int, list[str]]:
        """Vuelve a leer toda la copia. Devuelve (correctos, problemas)."""
        if not self.disponible() or not self.raiz.is_dir():
            raise ErrorGestor("No se encuentra la copia de los documentos. ¿Está conectado el disco?")
        m = self._manifiesto()
        archivos, bien, mal, dudosos = m["archivos"], 0, [], []
        for n, (ruta, (_, _, sha)) in enumerate(archivos.items(), 1):
            if cancelado():
                raise Cancelado("Comprobación cancelada.")
            progreso(n, f"Comprobando la copia: {n} de {len(archivos)}")
            try:
                if coincide(self.raiz / DOCUMENTOS / ruta, sha):
                    bien += 1
                else:
                    mal.append(f"{ruta}: falta o está dañado")
                    dudosos.append(ruta)
            except OSError as e:
                mal.append(f"{ruta}: {e.strerror}")
        if dudosos:  # se olvidan para que la próxima copia los vuelva a escribir
            for ruta in dudosos:
                del archivos[ruta]
            self._guardar(m)
        return bien, mal

    def recuperables(self) -> list[tuple[int, str, Path]]:
        """[(documento, ruta en la biblioteca, archivo en la copia)] de los que faltan en la biblioteca y están en la copia."""
        if not self.disponible() or not self.raiz.is_dir():
            raise ErrorGestor("No se encuentra la copia de los documentos. ¿Está conectado el disco?")
        self.srv.recuperacion.sincronizar()
        with self.srv.bd.sesion() as s:
            faltan = [(d.id, d.ruta, d.sha256) for d in s.scalars(select(Documento).where(Documento.estado == EstadoDoc.FALTANTE))]
        if not faltan:
            return []
        por_tamano: dict[str, Path] = {}
        buscados = {sha for _, _, sha in faltan}
        for ruta, (_, _, sha) in self._manifiesto()["archivos"].items():
            if sha in buscados and coincide(self.raiz / DOCUMENTOS / ruta, sha):
                por_tamano[sha] = self.raiz / DOCUMENTOS / ruta
        if buscados - por_tamano.keys() and (self.raiz / RETIRADOS).is_dir():
            for base, _, nombres in os.walk(self.raiz / RETIRADOS):
                for n in nombres:
                    sha = hash_archivo(Path(base) / n)
                    if sha in buscados:
                        por_tamano.setdefault(sha, Path(base) / n)
        return [(i, ruta, por_tamano[sha]) for i, ruta, sha in faltan if sha in por_tamano]

    def recuperar(self, lista: list[tuple[int, str, Path]], progreso: Callable[[int, str], None] = lambda n, t: None
                  ) -> tuple[int, list[str]]:
        """Devuelve a la biblioteca los que faltan. No sustituye nada: si el sitio está ocupado, lo dice."""
        hechos, problemas = 0, []
        with self.srv.candado:
            self.srv.biblioteca.comprobar()
            for n, (_, ruta, guardado) in enumerate(lista, 1):
                final = self.srv.biblioteca.fisica(ruta)
                progreso(n, f"Recuperando {final.name}")
                parcial = final.with_name(final.name + SUFIJO_PARCIAL)
                try:
                    if os.path.lexists(final):
                        raise ErrorGestor("ya hay otro archivo en su sitio")
                    final.parent.mkdir(parents=True, exist_ok=True)
                    copiar_a_disco(guardado, parcial)
                    if hash_archivo(parcial) != hash_archivo(guardado):
                        raise ErrorGestor("la copia no coincide")
                    renombrar_sin_sobrescribir(parcial, final)
                    hechos += 1
                except (OSError, ErrorGestor) as e:
                    if parcial.exists():
                        borrar_archivo(parcial)
                    problemas.append(f"{final.name}: {e}")
            self.srv.recuperacion.sincronizar()  # anota en el historial que han vuelto
        return hechos, problemas
