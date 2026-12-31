"""Elige proveedor, aplica límites y registra cada consulta."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from importlib import import_module
from threading import Lock

from sqlalchemy import func, select

from ..config import Configuracion
from ..database.database import BaseDatos
from ..database.models import ConsultaIA
from ..security.credentials_manager import leer_clave
from .ai_provider import ErrorIA, ProveedorIA, Respuesta, Uso


@dataclass(frozen=True)
class FichaProveedor:
    nombre: str
    clase: str
    modelos: dict[str, tuple[float, float]]  # modelo: USD por millón (entrada, salida)
    privacidad: str


# Precios publicados en diciembre de 2026; se pueden corregir en Configuración.
PROVEEDORES = {
    "anthropic": FichaProveedor("Anthropic Claude", "anthropic_provider.ProveedorAnthropic", {
        "claude-opus-5-6": (4.0, 20.0), "claude-sonnet-5-6": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50),
    }, "Claude Opus 5.6 exige que Anthropic conserve los datos 30 días."),
    "openai": FichaProveedor("OpenAI", "openai_provider.ProveedorOpenAI", {
        "gpt-6.2-sol": (2.0, 10.0), "gpt-6.1-terra": (1.0, 5.0), "gpt-5.6-luna": (0.20, 1.20),
        "gpt-6.3-astra": (8.0, 40.0),
    }, "Se pide a OpenAI que no almacene las respuestas; puede conservar registros de seguridad según sus condiciones."),
    "gemini": FichaProveedor("Google Gemini", "gemini_provider.ProveedorGemini", {
        "gemini-3.8-flash": (1.50, 7.50), "gemini-3.5-flash-lite": (0.30, 2.50), "gemini-3.1-flash-lite": (0.25, 1.50),
    }, "ATENCIÓN: en el nivel gratuito Google usa lo que envías para mejorar sus productos. "
       "Para documentos personales utiliza una cuenta de pago."),
}


def crear_proveedor(identificador: str, clave: str, modelo: str, base_url: str | None = None) -> ProveedorIA:
    if identificador not in PROVEEDORES:
        raise ErrorIA("El proveedor de IA configurado no existe.", detener=True)
    modulo, clase = PROVEEDORES[identificador].clase.split(".")
    # Los SDK tardan en cargarse: solo se importa el que se usa.
    return getattr(import_module(f".{modulo}", __package__), clase)(clave, modelo, base_url)


class GestorIA:
    def __init__(self, bd: BaseDatos, config: Configuracion):
        self.bd, self.config = bd, config
        self._candado = Lock()

    def comprobar_activa(self) -> None:
        if not self.config.ia_activa:
            raise ErrorIA("El análisis con IA está desactivado. Actívalo en Configuración.", detener=True)

    def proveedor(self) -> ProveedorIA:
        self.comprobar_activa()
        clave = leer_clave(self.config.ia_proveedor)
        if not clave:
            raise ErrorIA("Falta la clave API del proveedor. Añádela en Configuración.", detener=True)
        return crear_proveedor(self.config.ia_proveedor, clave, self.config.ia_modelo)

    def _coste(self, uso: Uso) -> float:
        return (uso.entrada * self.config.ia_precio_entrada + uso.salida * self.config.ia_precio_salida) / 1e6

    def estimar(self, caracteres: int) -> float:
        """Estimación prudente: unos 3 caracteres por token y una respuesta holgada."""
        return self._coste(Uso(caracteres // 3 + 800, 2000))

    def consumo(self) -> dict[str, float]:
        """Gasto del mes y consultas de hoy, en hora local."""
        hoy = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
        desfase = hoy.utcoffset() or timedelta()
        dia = hoy.replace(tzinfo=None) - desfase
        mes = hoy.replace(day=1, tzinfo=None) - desfase
        with self.bd.sesion() as s:
            return {"mes": s.scalar(select(func.sum(ConsultaIA.coste)).where(ConsultaIA.creada >= mes)) or 0.0,
                    "hoy": s.scalar(select(func.count()).select_from(ConsultaIA).where(ConsultaIA.creada >= dia))}

    def consultar(self, proveedor: ProveedorIA, sha256: str, instrucciones: str, mensaje: str,
                  esquema: dict) -> Respuesta:
        caracteres = len(instrucciones) + len(mensaje)
        # El gasto previsto se reserva antes de enviar, para que consultas simultáneas no lo rebasen.
        with self._candado:
            consumo, coste = self.consumo(), self.estimar(caracteres)
            if consumo["hoy"] >= self.config.ia_max_diario:
                raise ErrorIA("Se ha alcanzado el máximo de consultas de hoy (Configuración).", detener=True)
            if consumo["mes"] + coste > self.config.ia_presupuesto_mensual:
                raise ErrorIA(f"La consulta superaría el presupuesto mensual de {self.config.ia_presupuesto_mensual:.2f} "
                              f"USD (gastado: {consumo['mes']:.2f}).", detener=True)
            with self.bd.sesion() as s:
                fila = ConsultaIA(proveedor=self.config.ia_proveedor, modelo=proveedor.modelo, sha256=sha256,
                                  caracteres=caracteres, coste=coste)
                s.add(fila)
        try:
            r = proveedor.completar(instrucciones, mensaje, esquema)
        except ErrorIA as e:
            # Una solicitud rechazada no se cobra; una sin respuesta quizá sí, y conserva la estimación.
            self._anotar(fila.id, "ERROR", None if e.cobro_incierto else e.uso or Uso(), str(e))
            raise
        except Exception as e:
            self._anotar(fila.id, "ERROR", None, type(e).__name__)
            raise ErrorIA(f"Error inesperado al consultar la IA ({type(e).__name__}).") from e
        self._anotar(fila.id, "CORRECTA", r.uso)
        return r

    def _anotar(self, consulta_id: int, estado: str, uso: Uso | None, error: str = "") -> None:
        with self.bd.sesion() as s:
            fila = s.get(ConsultaIA, consulta_id)
            fila.estado, fila.error = estado, error
            if uso is not None:
                fila.tokens_entrada, fila.tokens_salida, fila.coste = uso.entrada, uso.salida, self._coste(uso)

    def consultas(self, limite: int = 200) -> list[ConsultaIA]:
        with self.bd.sesion() as s:
            return list(s.scalars(select(ConsultaIA).order_by(ConsultaIA.id.desc()).limit(limite)))

    def interrumpidas(self) -> None:
        """Al arrancar: lo que quedó a medias conserva su coste estimado."""
        with self.bd.sesion() as s:
            for fila in s.scalars(select(ConsultaIA).where(ConsultaIA.estado == "EN_CURSO")):
                fila.estado, fila.error = "INTERRUMPIDA", "El programa se cerró durante la consulta"


