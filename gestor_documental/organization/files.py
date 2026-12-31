"""Primitivas de archivo: hash, copia verificada y renombrado sin sobrescritura."""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import stat
import time
from pathlib import Path
from typing import Callable

from ..errors import ErrorOperacion

RESERVADOS = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
              *(f"LPT{i}" for i in range(1, 10))}
MAX_RUTA = 259  # límite clásico de Windows: más allá, el Explorador no abre el archivo


def hash_archivo(ruta: Path) -> str:
    with open(ruta, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def coincide(ruta: Path, sha256: str) -> bool:
    return ruta.is_file() and hash_archivo(ruta) == sha256


def con_reintentos(accion: Callable[[], object], intentos: int = 5, espera: float = 0.2) -> None:
    """Antivirus e indexadores bloquean archivos un instante: merece la pena insistir."""
    for i in range(intentos):
        try:
            accion()
            return
        except PermissionError:
            if i == intentos - 1:
                raise
            time.sleep(espera)


def renombrar_sin_sobrescribir(origen: Path, destino: Path) -> None:
    def accion():
        if os.name == "nt":
            os.rename(origen, destino)  # en Windows falla si el destino existe
        else:
            os.link(origen, destino)
            os.unlink(origen)
    con_reintentos(accion)


def borrar_archivo(ruta: Path) -> None:
    def accion():
        try:
            ruta.unlink()
        except PermissionError:
            modo = ruta.stat().st_mode
            if modo & stat.S_IWRITE:
                raise
            ruta.chmod(modo | stat.S_IWRITE)  # Windows no borra archivos de solo lectura
            try:
                ruta.unlink()
            except PermissionError:
                ruta.chmod(modo)
                raise
    con_reintentos(accion)


def copiar_a_disco(origen: Path, destino: Path) -> None:
    """Copia contenido y metadatos, y fuerza la escritura física."""
    shutil.copy2(origen, destino)
    destino.chmod(destino.stat().st_mode | stat.S_IWRITE)
    with open(destino, "rb+") as f:
        os.fsync(f.fileno())
    shutil.copystat(origen, destino)


def validar_nombre(nombre: str) -> str:
    """Comprueba un nombre de archivo o carpeta según las reglas de Windows."""
    if (not nombre or re.search(r'[<>:"/\\|?*\x00-\x1f]', nombre) or nombre[-1] in ". "
            or nombre.split(".")[0].strip().upper() in RESERVADOS):
        raise ErrorOperacion(f"«{nombre}» no es un nombre válido en Windows.")
    return nombre


def nombre_libre(ruta: Path) -> Path:
    """La misma ruta o, si está ocupada, «nombre (2).ext», «nombre (3).ext»..."""
    candidata, n = ruta, 2
    while os.path.lexists(candidata):
        candidata = ruta.with_name(f"{ruta.stem} ({n}){ruta.suffix}")
        n += 1
    return candidata


def se_solapan(a: Path, b: Path) -> bool:
    a, b = a.resolve(), b.resolve()
    return a.is_relative_to(b) or b.is_relative_to(a)
