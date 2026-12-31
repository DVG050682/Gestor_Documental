"""Versiones nuevas. Solo se consulta cuando el usuario lo pide, y no se envía ningún dato suyo."""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request

from . import __version__
from .errors import ErrorGestor

REPOSITORIO = "DVG050682/Gestor_Documental"
CONSULTA = f"https://api.github.com/repos/{REPOSITORIO}/releases/latest"
# La dirección que se abre es fija: no se usa la que venga en la respuesta.
DESCARGA = f"https://github.com/{REPOSITORIO}/releases/latest"


def numeros(version: str) -> tuple[int, ...]:
    if not re.fullmatch(r"v?\d{1,6}(\.\d{1,6}){0,3}", version):
        raise ValueError(version)
    partes = [int(n) for n in version.removeprefix("v").split(".")]
    return tuple(partes + [0] * (4 - len(partes)))


def buscar(actual: str = __version__) -> str | None:
    """Número de la versión publicada si es posterior a la instalada."""
    solicitud = urllib.request.Request(CONSULTA, headers={"User-Agent": "GestorDocumental", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(solicitud, timeout=15) as r:
            etiqueta = json.loads(r.read(1_000_000))["tag_name"]
        nueva = numeros(etiqueta)
    except urllib.error.HTTPError as e:
        if e.code == 404:  # todavía no hay ninguna versión publicada para descargar
            return None
        raise ErrorGestor("No se ha podido consultar si hay una versión nueva. Prueba más tarde.") from e
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ErrorGestor("No se ha podido consultar si hay una versión nueva. Comprueba la conexión.") from e
    return ".".join(map(str, nueva)) if nueva > numeros(actual) else None
