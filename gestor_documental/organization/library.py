"""La biblioteca: carpetas normales de Windows más una carpeta interna del programa."""
from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path, PurePosixPath
from typing import Iterator

from ..config import escribir_atomico
from ..database.models import nuevo_uid
from ..errors import BibliotecaNoDisponible, ErrorOperacion

PREFIJO = "bib://"
INTERNA = ".gestor_documental"
PAPELERA = f"{INTERNA}/papelera"
SUFIJO_PARCIAL = ".gd-parcial"
PENDIENTE = "99_PENDIENTE_REVISION"
CARPETAS_BASE = (
    "01_PERSONAL", "02_FAMILIA", "03_SALUD", "04_EDUCACION", "05_TRABAJO", "06_VIVIENDA",
    "07_VEHICULOS", "08_FINANZAS", "09_ADMINISTRACION", "10_CONTRATOS_Y_SEGUROS",
    "11_DOCUMENTACION_GENERAL", PENDIENTE,
)


def normalizar(texto: str) -> str:
    """Para comparar nombres: sin tildes, mayúsculas ni signos."""
    sin_tildes = "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))
    return " ".join(re.findall(r"[^\W_]+", sin_tildes.casefold()))


def es_auxiliar(nombre: str) -> bool:
    """Archivos del sistema o temporales que no son documentos."""
    return (nombre.lower() in {"desktop.ini", "thumbs.db", ".ds_store"}
            or nombre.startswith("~$") or nombre.endswith(SUFIJO_PARCIAL))


def _error_recorrido(e: OSError):
    raise e  # una carpeta ilegible no puede pasar por «carpeta vacía»


class Biblioteca:
    def __init__(self, raiz: Path, identificador: str):
        self.raiz = raiz.resolve()
        self.id = identificador

    # --- creación e identidad ---------------------------------------------------------
    @classmethod
    def preparar(cls, raiz: Path) -> "Biblioteca":
        """Crea (o adopta, si ya lo era) una biblioteca en la carpeta indicada."""
        raiz.mkdir(parents=True, exist_ok=True)
        identificador = cls._leer_id(raiz)
        if identificador is None:
            identificador = nuevo_uid()
            escribir_atomico(raiz / INTERNA / "biblioteca.json",
                             json.dumps({"id": identificador, "formato": 1}))
        for nombre in CARPETAS_BASE:
            (raiz / nombre).mkdir(exist_ok=True)
        return cls(raiz, identificador)

    @staticmethod
    def _leer_id(raiz: Path) -> str | None:
        try:
            return json.loads((raiz / INTERNA / "biblioteca.json").read_text("utf-8"))["id"]
        except FileNotFoundError:
            return None
        except (OSError, ValueError, KeyError, TypeError) as e:
            raise BibliotecaNoDisponible(f"No se puede identificar la biblioteca {raiz}: {e}") from e

    def comprobar(self) -> None:
        """Evita trabajar si el disco no está conectado o hay otro en su lugar."""
        if not self.raiz.is_dir():
            raise BibliotecaNoDisponible(
                f"No se encuentra la biblioteca en {self.raiz}. ¿Está conectado el disco?")
        if self._leer_id(self.raiz) != self.id:
            raise BibliotecaNoDisponible(
                f"La carpeta {self.raiz} no contiene la biblioteca esperada. No se ha tocado nada.")

    # --- rutas lógicas ----------------------------------------------------------------
    def logica(self, ruta: Path) -> str:
        """Ruta para guardar: relativa si está en la biblioteca, absoluta si no."""
        absoluta = Path(os.path.abspath(ruta))
        if absoluta.is_relative_to(self.raiz):
            return PREFIJO + absoluta.relative_to(self.raiz).as_posix()
        return str(absoluta)

    def fisica(self, logica: str) -> Path:
        if not logica.startswith(PREFIJO):
            return Path(logica)
        relativa = PurePosixPath(logica[len(PREFIJO):])
        if relativa.is_absolute() or ".." in relativa.parts or ":" in str(relativa):
            raise ErrorOperacion("Ruta de biblioteca no válida.")
        return self.raiz.joinpath(*relativa.parts)

    def accesible(self, logica: str) -> bool:
        """¿Está conectada la unidad de esta ruta? (no si existe el archivo)"""
        if logica.startswith(PREFIJO):
            try:
                self.comprobar()
                return True
            except BibliotecaNoDisponible:
                return False
        return Path(Path(logica).anchor).exists()

    def carpeta(self, relativa: str) -> Path:
        """Carpeta de documentos dentro de la biblioteca, a partir de texto del usuario."""
        from .files import validar_nombre
        partes = [validar_nombre(p.strip()) for p in relativa.replace("\\", "/").split("/") if p.strip()]
        if not partes or partes[0].lower() == INTERNA:
            raise ErrorOperacion("Elige una carpeta dentro de la biblioteca.")
        ruta = self.raiz
        for parte in partes:
            if ruta.is_dir():
                # «Médicos» y «medicos» son la misma carpeta: se aprovecha la que ya existe.
                nombres = [d.name for d in ruta.iterdir() if d.is_dir() and d.name.lower() != INTERNA]
                if parte not in nombres:
                    parte = next((n for n in nombres if normalizar(n) and normalizar(n) == normalizar(parte)), parte)
            ruta = ruta / parte
        if not ruta.resolve().is_relative_to(self.raiz):  # enlaces que salen fuera
            raise ErrorOperacion("Esa carpeta apunta fuera de la biblioteca.")
        return ruta

    # --- recorrido --------------------------------------------------------------------
    def carpetas(self) -> list[str]:
        salida = []
        for base, dirs, _ in os.walk(self.raiz):
            dirs[:] = sorted(d for d in dirs if d != INTERNA)
            salida += [(Path(base) / d).relative_to(self.raiz).as_posix() for d in dirs]
        return sorted(salida)

    def archivos(self) -> Iterator[Path]:
        """Documentos de la biblioteca, incluidos los de la papelera."""
        for base, dirs, nombres in os.walk(self.raiz, onerror=_error_recorrido):
            if INTERNA in dirs:
                dirs.remove(INTERNA)
            yield from (Path(base) / n for n in nombres if not es_auxiliar(n))
        papelera = self.raiz / PAPELERA
        if papelera.is_dir():
            for base, _, nombres in os.walk(papelera, onerror=_error_recorrido):
                yield from (Path(base) / n for n in nombres if not es_auxiliar(n))
