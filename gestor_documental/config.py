"""Configuración persistente (JSON). Nunca contiene credenciales."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from .errors import ErrorConfiguracion


def carpeta_datos() -> Path:
    """Carpeta local de la aplicación (base de datos, configuración, copias, logs)."""
    forzada = os.environ.get("GESTOR_DOCUMENTAL_DATOS")
    if forzada:
        return Path(forzada)
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "GestorDocumental"


def escribir_atomico(ruta: Path, texto: str) -> None:
    """Sustituye el archivo de una vez: o queda el antiguo o el nuevo, nunca a medias."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_name(ruta.name + ".tmp")
    with open(temporal, "w", encoding="utf-8") as f:
        f.write(texto)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporal, ruta)


@dataclass
class Configuracion:
    ruta: Path
    carpeta_origen: str = ""
    carpeta_destino: str = ""
    biblioteca_id: str = ""
    carpeta_copias: str = ""  # segunda ubicación opcional para las copias
    copias_automaticas_a_conservar: int = 20
    dias_entre_copias: int = 1
    vigilar_origen: bool = True
    carpeta_copia_documentos: str = ""  # copia completa de la biblioteca, mejor en otro disco
    dias_entre_copias_documentos: int = 7  # 0: solo cuando el usuario lo pida
    avisos_antelacion: list = field(default_factory=lambda: [60, 30, 7, 0])  # días antes de un vencimiento
    notificaciones: bool = True
    orden_documentos: str = "Incorporado|desc"  # columna y sentido del Explorador documental
    columnas: dict = field(default_factory=dict)  # anchos elegidos por el usuario en cada lista
    vista_previa: bool = True
    idioma: str = "es"  # de la pantalla: es, en o zh. Lo guardado sigue en español
    nombre_titular: str = ""  # para separar sus documentos de los de su familia; no se envía a la IA
    # Inteligencia artificial. La clave va al Administrador de credenciales, nunca aquí.
    ia_activa: bool = False
    ia_proveedor: str = "anthropic"
    ia_modelo: str = "claude-opus-5-6"
    ia_precio_entrada: float = 4.0  # USD por millón de tokens
    ia_precio_salida: float = 20.0
    ia_presupuesto_mensual: float = 5.0
    ia_max_diario: int = 200
    ia_simultaneas: int = 2
    ia_max_caracteres: int = 20000
    ia_exclusiones: str = ""  # un término por línea
    # Claves de versiones futuras: se conservan aunque esta versión no las entienda.
    desconocidas: dict = field(default_factory=dict)

    @classmethod
    def cargar(cls, ruta: Path) -> "Configuracion":
        if not ruta.exists():
            return cls(ruta)
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
            if not isinstance(datos, dict):
                raise ValueError("formato inesperado")
            propias = {f.name: f.type for f in fields(cls)}
            for interna in ("ruta", "desconocidas"):
                propias.pop(interna)
            valores = {k: v for k, v in datos.items() if k in propias}
            for clave, valor in valores.items():
                admitidos = {"int": int, "float": (int, float), "bool": bool, "dict": dict, "list": list}.get(propias[clave], str)
                if not isinstance(valor, admitidos):
                    raise ValueError(f"valor no válido en «{clave}»")
        except (OSError, ValueError) as e:
            # No se inventa una configuración nueva: podría apuntar a otra biblioteca.
            raise ErrorConfiguracion(
                f"No se puede leer la configuración ({ruta}): {e}.\n"
                "No se ha modificado nada. Corrige o aparta ese archivo y vuelve a abrir el programa."
            ) from e
        return cls(ruta, **valores,
                   desconocidas={k: v for k, v in datos.items() if k not in propias})

    def como_dict(self) -> dict:
        datos = asdict(self)
        datos.pop("ruta")
        return {**datos.pop("desconocidas"), **datos}

    def guardar(self) -> None:
        escribir_atomico(self.ruta, json.dumps(self.como_dict(), ensure_ascii=False, indent=2))
