"""Duplicados: archivos idénticos (SHA-256) y parecidos (por texto o por aspecto). Todo es local.

Aquí no se borra nada: retirar una copia es enviarla a la papelera o, si está en la carpeta de origen,
quitarla de la bandeja sin tocar el archivo.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import ceil
from pathlib import Path
from threading import Lock
from typing import Callable

from sqlalchemy import select

from ..database.models import (Descarte, Documento, Entrada, EstadoDoc, EstadoEntrada, Huella, TextoExtraido)
from ..errors import Cancelado, ErrorGestor
from ..organization.coherence import nombre_claro
from ..organization.files import coincide
from ..organization.library import normalizar
from ..security.recovery_manager import ResultadoLote
from . import document_reader, pdf_reader

PARECIDO_TEXTO = 0.80
PARECIDO_ESCANEO = 0.50  # el OCR del mismo papel cambia mucho de una foto a otra
PARECIDO_ASPECTO = 0.65
EN_COMUN = 3  # palabras raras compartidas para llegar a comparar dos textos
MIN_PALABRAS, MIN_BITS = 15, 20  # con menos, el parecido no significa nada
VISUALES = {".pdf", *pdf_reader.IMAGENES}


@dataclass(frozen=True)
class Copia:
    clave: str  # «D5» documento de la biblioteca, «E12» archivo de la bandeja
    sha256: str
    nombre: str
    ruta: Path
    carpeta: str
    tamano: int
    con_propuesta: bool = True

    @property
    def en_biblioteca(self) -> bool:
        return self.clave[0] == "D"

    @property
    def id(self) -> int:
        return int(self.clave[1:])


@dataclass
class Grupo:
    copias: list[Copia]
    parecido: dict[str, float]  # clave → parecido con la copia más próxima (1.0 = idéntica)

    @property
    def identico(self) -> bool:
        return len({c.sha256 for c in self.copias}) == 1


def palabras(texto: str) -> frozenset[str]:
    # Quitar tildes es lento: se hace una vez por palabra distinta y solo con las que pueden tenerlas.
    distintas = set(texto.split())
    con_tilde = {p for p in distintas if not p.isascii()}
    sin_tilde = re.sub(r"[^a-z0-9]+", " ", " ".join(distintas - con_tilde).lower())
    return frozenset(p for p in (sin_tilde + " " + normalizar(" ".join(con_tilde))).split() if len(p) >= 3 or p.isdigit())


def parecido_visual(a: Huella, b: Huella) -> float:
    if a.paginas != b.paginas or not a.bits or a.digital or b.digital:
        return 0.0
    pares = [(int(x, 16), int(y, 16)) for x, y in zip(a.bits, b.bits)]
    utiles = [(x, y) for x, y in pares if min(x.bit_count(), y.bit_count()) >= MIN_BITS]
    if not utiles:
        return 0.0
    return min(1 - (x ^ y).bit_count() / (x | y).bit_count() for x, y in utiles)


def parejas_de_texto(textos: dict[str, frozenset[str]], escaneos: set[str]):
    """Da (a, b, parecido) de las parejas que superan su umbral, sin comparar todas con todas.

    Dos conjuntos con parecido ≥ t comparten por fuerza varias de sus palabras menos comunes: al menos `EN_COMUN` entre
    las primeras `n - ⌈t·n⌉ + EN_COMUN` de cada uno, ordenadas de más rara a más frecuente.
    """
    frecuencia = Counter(p for palabras_ in textos.values() for p in palabras_)
    orden = {sha: sorted(p, key=lambda w: (frecuencia[w], w)) for sha, p in textos.items()}
    vistas = set()
    for umbral, indexados in ((PARECIDO_TEXTO, textos.keys() - escaneos), (PARECIDO_ESCANEO, escaneos)):
        def raras(sha: str) -> list[str]:
            n = len(orden[sha])
            return orden[sha][:n - ceil(umbral * n - 1e-9) + EN_COMUN]
        indice = defaultdict(list)
        for sha in indexados:
            for palabra in raras(sha):
                indice[palabra].append(sha)
        for a in indexados if umbral == PARECIDO_TEXTO else textos:
            for b, veces in Counter(b for palabra in raras(a) for b in indice.get(palabra, ())).items():
                if veces < EN_COMUN:
                    continue
                pareja = (min(a, b), max(a, b))
                menor, mayor = sorted((len(textos[a]), len(textos[b])))
                if a == b or pareja in vistas or menor < umbral * mayor:
                    continue
                vistas.add(pareja)
                comunes = len(textos[a] & textos[b])
                if (valor := comunes / (menor + mayor - comunes)) >= umbral:
                    yield *pareja, valor


class DetectorDuplicados:
    def __init__(self, bd, bib, bandeja, organizador):
        self.bd, self.bib, self.bandeja, self.organizador = bd, bib, bandeja, organizador
        self._palabras: dict[tuple[str, str], frozenset[str]] = {}
        self._candado = Lock()
        self._ultimos: tuple = (None, {})  # comparar es lo caro: se repite solo si algo ha cambiado

    # --- datos ------------------------------------------------------------------------
    def _copias(self) -> list[Copia]:
        with self.bd.sesion() as s:
            docs = [Copia(f"D{d.id}", d.sha256, Path(d.ruta).name, self.bib.fisica(d.ruta),
                          self.bib.fisica(d.ruta).parent.relative_to(self.bib.raiz).as_posix(), d.tamano)
                    for d in s.scalars(select(Documento).where(Documento.estado == EstadoDoc.ACTIVO))]
            # Lo ya incorporado es el original que se dejó en su sitio al copiar: no es un duplicado que resolver.
            entradas = [Copia(f"E{e.id}", e.sha256, Path(e.ruta).name, Path(e.ruta), str(Path(e.ruta).parent), e.tamano,
                              bool(e.propuesta))
                        for e in s.scalars(select(Entrada).where(Entrada.estado.not_in(
                            (EstadoEntrada.INCORPORADO, EstadoEntrada.RECHAZADO))))]
        return docs + entradas

    def _completar(self, copias: list[Copia], progreso, cancelado) -> None:
        """Calcula lo que falte: aspecto de escaneos y fotos, y texto de los documentos digitales (sin OCR)."""
        with self.bd.sesion() as s:
            con_huella = set(s.scalars(select(Huella.sha256)))
            con_texto = set(s.scalars(select(TextoExtraido.sha256)))
        unicas = {c.sha256: c for c in copias}
        for n, (sha, c) in enumerate(unicas.items(), 1):
            if cancelado():
                raise Cancelado("Búsqueda cancelada. Lo ya examinado se conserva.")
            progreso(n, f"Examinando {n} de {len(unicas)}: {c.nombre}")
            extension, digital = c.ruta.suffix.lower(), False
            try:
                if extension in VISUALES and sha not in con_huella:
                    paginas, digital, bits = pdf_reader.huella(c.ruta)
                    with self.bd.sesion() as s:
                        s.merge(Huella(sha256=sha, paginas=paginas, digital=digital, bits=bits))
                if sha not in con_texto and (digital or extension in document_reader.LEGIBLES - VISUALES):
                    lectura = document_reader.leer(c.ruta)
                    with self.bd.sesion() as s:
                        s.merge(TextoExtraido(sha256=sha, texto=lectura.texto, metodo=lectura.metodo, aviso=lectura.aviso))
            except (ErrorGestor, OSError):
                continue  # dañado o protegido: queda la comparación exacta

    def _pares(self, shas: set[str]) -> dict[tuple[str, str], float]:
        """Parejas parecidas entre contenidos distintos."""
        with self._candado:  # varias pantallas pueden pedirlo a la vez: se calcula una sola
            return self._calcular_pares(shas)

    def _calcular_pares(self, shas: set[str]) -> dict[tuple[str, str], float]:
        with self.bd.sesion() as s:
            huellas = [h for h in s.scalars(select(Huella)) if h.sha256 in shas]
            metodos = {x: m for x, m in s.execute(select(TextoExtraido.sha256, TextoExtraido.metodo)) if x in shas}
            nuevos = [sha for sha, metodo in metodos.items() if (sha, metodo) not in self._palabras]
            for i in range(0, len(nuevos), 500):
                for sha, contenido in s.execute(select(TextoExtraido.sha256, TextoExtraido.texto).where(
                        TextoExtraido.sha256.in_(nuevos[i:i + 500]))):
                    self._palabras[sha, metodos[sha]] = palabras(contenido)
            descartados = set(s.scalars(select(Descarte.clave)))
        firma = (frozenset(shas), frozenset(h.sha256 for h in huellas), frozenset(metodos.items()), frozenset(descartados))
        if self._ultimos[0] == firma:
            return self._ultimos[1]
        pares: dict[tuple[str, str], float] = {}

        def anotar(a: str, b: str, valor: float) -> None:
            pareja = (min(a, b), max(a, b))
            if self.clave(*pareja) not in descartados:
                pares[pareja] = max(valor, pares.get(pareja, 0))

        textos = {sha: p for sha, m in metodos.items() if len(p := self._palabras[sha, m]) >= MIN_PALABRAS}
        for a, b, valor in parejas_de_texto(textos, {sha for sha in textos if metodos[sha] != "TEXTO"}):
            anotar(a, b, min(valor, 0.99))
        por_paginas = defaultdict(list)
        for h in huellas:
            if h.bits and not h.digital:
                por_paginas[h.paginas].append(h)
        for lista in por_paginas.values():
            primera = [int(h.bits[0], 16) for h in lista]
            for i, a in enumerate(lista):
                x = primera[i]
                for j in range(i + 1, len(lista)):
                    y = primera[j]
                    # Descarte rápido por la primera página, salvo que esté casi en blanco.
                    if ((x & y).bit_count() >= PARECIDO_ASPECTO * (x | y).bit_count() or
                            min(x.bit_count(), y.bit_count()) < MIN_BITS):
                        if (valor := parecido_visual(a, lista[j])) >= PARECIDO_ASPECTO:
                            anotar(a.sha256, lista[j].sha256, min(valor, 0.99))
        self._ultimos = (firma, pares)
        return pares

    @staticmethod
    def clave(a: str, b: str) -> str:
        return f"duplicado|{min(a, b)}|{max(a, b)}"

    # --- consultas --------------------------------------------------------------------
    def buscar(self, completo: bool = True, progreso: Callable[[int, str], None] = lambda n, t: None,
               cancelado: Callable[[], bool] = lambda: False) -> list[Grupo]:
        """Grupos de copias. Sin `completo` usa solo lo ya examinado, para respuestas inmediatas."""
        if completo:
            self.bandeja.sincronizar()
        copias = self._copias()
        if completo:
            self._completar(copias, progreso, cancelado)
        por_sha = defaultdict(list)
        for c in copias:
            por_sha[c.sha256].append(c)
        pares = self._pares(set(por_sha))
        jefe = {sha: sha for sha in por_sha}

        def raiz(x: str) -> str:
            while jefe[x] != x:
                jefe[x] = jefe[jefe[x]]
                x = jefe[x]
            return x
        mejor: dict[str, float] = {}
        for (a, b), valor in pares.items():
            jefe[raiz(a)] = raiz(b)
            for x in (a, b):
                mejor[x] = max(valor, mejor.get(x, 0))
        familias = defaultdict(list)
        for sha, lista in por_sha.items():
            familias[raiz(sha)] += lista
        grupos = []
        for lista in familias.values():
            if len(lista) > 1:
                lista.sort(key=lambda c: (not c.en_biblioteca, not c.con_propuesta, not nombre_claro(c.nombre),
                                          len(str(c.ruta)), str(c.ruta)))
                grupos.append(Grupo(lista, {c.clave: 1.0 if len(por_sha[c.sha256]) > 1 else mejor[c.sha256] for c in lista}))
        return sorted(grupos, key=lambda g: (g.identico, g.copias[0].nombre.casefold()))

    def de_entrada(self, entrada_id: int) -> str:
        """Frase para la ficha de la bandeja, o cadena vacía."""
        clave = f"E{entrada_id}"
        for g in self.buscar(completo=False):
            propia = next((c for c in g.copias if c.clave == clave), None)
            if propia:
                otra = next(c for c in g.copias if c.clave != clave)
                donde = f"ya está en la biblioteca, en {otra.carpeta}" if otra.en_biblioteca else "también en la bandeja"
                igual = "Idéntico" if otra.sha256 == propia.sha256 else "Muy parecido"
                resto = f" y {len(g.copias) - 2} más" if len(g.copias) > 2 else ""
                return f"{igual} a «{otra.nombre}» ({donde}){resto}. Míralo en Duplicados."
        return ""

    def comparar(self, a, b) -> str:
        """Diferencias entre dos textos. Vale cualquier objeto con `nombre` y `sha256`."""
        if a.sha256 == b.sha256:
            return "Son idénticos: el contenido es exactamente el mismo."
        with self.bd.sesion() as s:
            textos = [t.texto if (t := s.get(TextoExtraido, x.sha256)) else "" for x in (a, b)]
        if not all(palabras(t) for t in textos):
            return "Se parecen por su aspecto. Al menos uno no tiene el texto leído, así que compáralos a la vista."

        def solo(este: str, otro: str) -> str:
            otras = palabras(otro)
            vistas = dict.fromkeys(p for p in re.findall(r"[\w.,/€-]+", este) if palabras(p) - otras)
            return " · ".join(list(vistas)[:60]) or "(nada)"
        return (f"Solo en «{a.nombre}»:\n{solo(*textos)}\n\nSolo en «{b.nombre}»:\n{solo(*reversed(textos))}\n\n"
                "En fotos y escaneos muchas diferencias son errores de lectura, no cambios reales.")

    # --- decisiones -------------------------------------------------------------------
    def no_son(self, copias: list[Copia]) -> None:
        shas = sorted({c.sha256 for c in copias})
        if len(shas) < 2:
            raise ErrorGestor("Son archivos idénticos: su contenido es exactamente el mismo.")
        with self.bd.sesion() as s:
            for i, a in enumerate(shas):
                for b in shas[i + 1:]:
                    s.merge(Descarte(clave=self.clave(a, b)))

    def retirar(self, grupo: Grupo, claves: set[str], progreso: Callable[[int, str], None] = lambda n, t: None
                ) -> ResultadoLote:
        """Retira copias dejando siempre al menos una, comprobada en el disco en ese momento."""
        fuera = [c for c in grupo.copias if c.clave in claves]
        quedan = [c for c in grupo.copias if c.clave not in claves]
        docs = [c for c in fuera if c.en_biblioteca]
        if not fuera:
            return ResultadoLote()
        if not quedan:
            raise ErrorGestor("Tiene que quedar al menos una copia de cada grupo.")
        if docs and not any(c.en_biblioteca for c in quedan):
            raise ErrorGestor("La copia que se queda todavía no está en la biblioteca. Apruébala antes en la bandeja.")
        validas = [c for c in quedan if c.en_biblioteca] if docs else quedan
        if not any(self._sigue(c) for c in validas):
            raise ErrorGestor("La copia que se iba a conservar no está disponible o ha cambiado. No se ha retirado nada.")
        resultado = ResultadoLote()
        if docs:
            resultado = self.organizador.a_papelera([c.id for c in docs], progreso)
        entradas = [c.id for c in fuera if not c.en_biblioteca]
        if entradas:
            self.bandeja.marcar(entradas, EstadoEntrada.RECHAZADO)
            resultado.correctas += entradas
        return resultado

    @staticmethod
    def _sigue(c: Copia) -> bool:
        try:
            return coincide(c.ruta, c.sha256)
        except OSError:
            return False

    def sobrantes_identicos(self) -> list[tuple[Copia, list[Copia]]]:
        """(la que se queda, las que sobran) para los archivos idénticos repetidos en la bandeja."""
        por_sha = defaultdict(list)
        for g in self.buscar(completo=False):
            for c in g.copias:
                por_sha[c.sha256].append(c)
        return [(lista[0], [c for c in lista[1:] if not c.en_biblioteca]) for lista in por_sha.values()
                if any(not c.en_biblioteca for c in lista[1:])]

    def retirar_sobrantes(self) -> int:
        total = 0
        for queda, sobran in self.sobrantes_identicos():
            total += len(self.retirar(Grupo([queda, *sobran], {}), {c.clave for c in sobran}).correctas)
        return total
