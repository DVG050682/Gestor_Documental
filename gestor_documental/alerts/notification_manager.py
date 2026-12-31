"""Avisos con el programa cerrado: arranque con Windows, si el usuario lo pide, y consulta sin abrir la aplicación."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from ..config import Configuracion
from ..database.database import BaseDatos
from ..errors import ErrorGestor
from ..security.instance_lock import BloqueoInstancia
from .alert_manager import Aviso, GestorAlertas

CLAVE, VALOR = r"Software\Microsoft\Windows\CurrentVersion\Run", "GestorDocumentalAvisos"
OPCION = "--avisos"


def orden() -> str:
    """Lo que ejecuta Windows al iniciar sesión. `pythonw` no abre una ventana negra."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" {OPCION}'
    python = Path(sys.executable).with_name("pythonw.exe")
    return f'"{python if python.exists() else sys.executable}" "{Path(__file__).resolve().parents[2] / "main.py"}" {OPCION}'


def al_iniciar_windows() -> bool:
    if os.name != "nt":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CLAVE) as k:
            return bool(winreg.QueryValueEx(k, VALOR)[0])
    except FileNotFoundError:
        return False


def fijar_al_iniciar(activo: bool) -> None:
    """Solo afecta al usuario actual y se quita desmarcando la casilla."""
    if os.name != "nt":
        raise ErrorGestor("Esta opción solo existe en Windows.")
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CLAVE) as k:
        if activo:
            winreg.SetValueEx(k, VALOR, 0, winreg.REG_SZ, orden())
        else:
            try:
                winreg.DeleteValue(k, VALOR)
            except FileNotFoundError:
                pass


def redactar(avisos: list[Aviso]) -> tuple[str, str]:
    """(título, texto) de la notificación."""
    def linea(a: Aviso) -> str:
        return f"{a.concepto}{f' ({a.persona})' if a.persona else ''}: {'venció ' if a.dias() < 0 else ''}{a.cuando()}"
    titulo = "Tienes un vencimiento" if len(avisos) == 1 else f"Tienes {len(avisos)} vencimientos"
    resto = f"\ny {len(avisos) - 3} más" if len(avisos) > 3 else ""
    return titulo, "\n".join(linea(a) for a in avisos[:3]) + resto


def _no_migrar():
    raise ErrorGestor("La base de datos se actualizará al abrir el programa.")


def consultar(datos: Path, marcar: bool = True) -> list[Aviso]:
    """Avisos pendientes, sin arrancar el resto. Si el programa está abierto ya avisa él: devuelve una lista vacía."""
    if not (datos / "gestor.db").exists():
        return []
    bloqueo = BloqueoInstancia(datos / "gestor.lock")
    try:
        bloqueo.adquirir()
    except ErrorGestor:
        return []
    bd = BaseDatos(datos / "gestor.db", antes_de_migrar=_no_migrar)
    try:
        config = Configuracion.cargar(datos / "config.json")
        bd.abrir()
        gestor = GestorAlertas(bd, config)
        avisos = gestor.por_avisar() if config.notificaciones else []
        if marcar:
            gestor.avisadas(avisos)
        return avisos
    finally:
        bd.cerrar()
        bloqueo.liberar()
