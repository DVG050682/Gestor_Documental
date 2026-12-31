"""Claves API en el Administrador de credenciales de Windows."""
from __future__ import annotations

import keyring
from keyring.errors import KeyringError, PasswordDeleteError

from ..errors import ErrorGestor

SERVICIO = "GestorDocumental"


def leer_clave(proveedor: str) -> str | None:
    try:
        return keyring.get_password(SERVICIO, proveedor)
    except KeyringError as e:
        raise ErrorGestor("No se puede acceder al Administrador de credenciales de Windows.") from e


def guardar_clave(proveedor: str, clave: str) -> None:
    try:
        keyring.set_password(SERVICIO, proveedor, clave.strip())
    except KeyringError as e:
        raise ErrorGestor("No se ha podido guardar la clave en Windows.") from e


def borrar_clave(proveedor: str) -> None:
    try:
        keyring.delete_password(SERVICIO, proveedor)
    except PasswordDeleteError:
        pass  # no había clave
    except KeyringError as e:
        raise ErrorGestor("No se ha podido borrar la clave de Windows.") from e
