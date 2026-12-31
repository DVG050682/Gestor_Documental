"""Contrato común de los proveedores de IA. El resto del programa solo conoce esto."""
from __future__ import annotations

import json
from abc import ABC, abstractmethod
from dataclasses import dataclass

from ..errors import ErrorGestor

MAX_TOKENS = 8000  # respuesta más razonamiento interno del modelo
ESPERA = 120.0  # segundos por intento
REINTENTOS = 3


@dataclass
class Uso:
    entrada: int = 0
    salida: int = 0


@dataclass
class Respuesta:
    datos: dict
    uso: Uso


class ErrorIA(ErrorGestor):
    """`detener`: no tiene sentido seguir con los demás documentos."""

    def __init__(self, mensaje: str, detener: bool = False, uso: Uso | None = None, cobro_incierto: bool = False):
        super().__init__(mensaje)
        self.detener, self.uso, self.cobro_incierto = detener, uso, cobro_incierto


class ProveedorIA(ABC):
    def __init__(self, clave: str, modelo: str, base_url: str | None = None):
        """`base_url` solo lo usan las pruebas; en uso normal es la API oficial."""
        self.modelo = modelo

    @abstractmethod
    def completar(self, instrucciones: str, mensaje: str, esquema: dict) -> Respuesta:
        """Respuesta JSON que sigue `esquema`, o ErrorIA."""

    @abstractmethod
    def modelos(self) -> list[str]:
        """Modelos disponibles para esta clave. Sirve también para probar la conexión."""


def interpretar(texto: str, uso: Uso) -> Respuesta:
    try:
        datos = json.loads(texto)
        if not isinstance(datos, dict):
            raise ValueError
    except ValueError as e:
        raise ErrorIA("La IA ha devuelto una respuesta que no se puede interpretar.", uso=uso) from e
    return Respuesta(datos, uso)


def error_http(codigo: int) -> ErrorIA:
    """Mensajes comunes; el texto del proveedor no se muestra porque puede repetir contenido."""
    if codigo in (401, 403):
        return ErrorIA("El proveedor ha rechazado la clave API o no tiene permisos.", detener=True)
    if codigo == 402:
        return ErrorIA("La cuenta del proveedor no tiene saldo.", detener=True)
    if codigo == 404:
        return ErrorIA("El modelo configurado no existe o no está disponible para tu cuenta.", detener=True)
    if codigo == 429:
        return ErrorIA("El proveedor ha limitado las solicitudes o la cuenta no tiene saldo. Inténtalo más tarde.",
                       detener=True)
    if codigo >= 500:
        return ErrorIA("El servicio del proveedor falla en este momento. Inténtalo más tarde.", detener=True)
    return ErrorIA(f"El proveedor ha rechazado la solicitud (código {codigo}).")


AGOTADO = "El proveedor de IA ha tardado demasiado en responder."
SIN_CONEXION = "No hay conexión con el proveedor de IA. El resto del programa sigue funcionando."
