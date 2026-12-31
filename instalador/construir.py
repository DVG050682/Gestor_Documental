"""Crea el instalador de Windows: python instalador/construir.py

1. Empaqueta el programa con PyInstaller. 2. Lo prueba ya empaquetado, con documentos ficticios. 3. Crea el instalador con Inno
Setup. Si algo falla se detiene, así que nunca deja un instalador sin comprobar.

Necesita `pip install -r requirements-dev.txt` e Inno Setup 7 (https://jrsoftware.org/isdl.php), instalado o en
build/herramientas/innosetup. La variable ISCC permite indicar otra ruta.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
BUILD, DIST = RAIZ / "build", RAIZ / "dist"
PROGRAMA = BUILD / "programa" / "GestorDocumental"
sys.path.insert(0, str(RAIZ))

from gestor_documental import __version__  # noqa: E402
from gestor_documental.diagnostico import OPCION  # noqa: E402


def buscar_iscc() -> Path:
    candidatos = [os.environ.get("ISCC"), BUILD / "herramientas" / "innosetup" / "ISCC.exe", shutil.which("iscc")]
    for base in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        if os.environ.get(base):
            candidatos += [Path(os.environ[base]) / sub / "Inno Setup 7" / "ISCC.exe" for sub in ("", "Programs")]
    for c in candidatos:
        if c and Path(c).is_file():
            return Path(c)
    sys.exit("No se encuentra Inno Setup 7. Descárgalo de https://jrsoftware.org/isdl.php")


def crear_icono(destino: Path) -> None:
    """El mismo dibujo de la ventana, en los tamaños que usa Windows."""
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QGuiApplication

    from gestor_documental.interface.notifier import dibujar_icono
    app = QGuiApplication.instance() or QGuiApplication([])
    imagenes = []
    for lado in (16, 24, 32, 48, 64, 128, 256):
        memoria = QBuffer()
        memoria.open(QIODevice.OpenModeFlag.WriteOnly)
        dibujar_icono(lado).save(memoria, "PNG")
        imagenes.append((lado, bytes(memoria.data())))
    cabecera, posicion = struct.pack("<HHH", 0, 1, len(imagenes)), 6 + 16 * len(imagenes)
    for lado, datos in imagenes:
        cabecera += struct.pack("<BBBBHHII", lado % 256, lado % 256, 0, 0, 1, 32, len(datos), posicion)
        posicion += len(datos)
    destino.parent.mkdir(exist_ok=True)
    destino.write_bytes(cabecera + b"".join(d for _, d in imagenes))
    del app


def comprobar(programa: Path) -> None:
    informe = BUILD / "comprobacion.txt"
    informe.unlink(missing_ok=True)
    # Sin las variables de este entorno: el programa tiene que valerse solo.
    limpio = {k: v for k, v in os.environ.items() if not k.upper().startswith(("PYTHON", "QT_", "VIRTUAL_ENV"))}
    limpio["PATH"] = os.path.join(os.environ["SystemRoot"], "System32")
    r = subprocess.run([programa, OPCION, informe], env=limpio, timeout=600)
    print(informe.read_text("utf-8") if informe.exists() else "El programa no ha dejado informe.")
    if r.returncode or not informe.exists():
        sys.exit("El programa empaquetado no funciona: no se crea el instalador.")


def reunir_licencias(destino: Path) -> None:
    """La del programa y las de sus componentes tienen que acompañar al instalador."""
    shutil.rmtree(destino, ignore_errors=True)
    # PySide6 no trae el texto de la LGPL, así que va en el proyecto.
    shutil.copytree(RAIZ / "instalador" / "licencias", destino)
    shutil.copy(RAIZ / "LICENSE", destino.parent / "LICENSE.txt")
    shutil.copy(RAIZ / "gestor_documental" / "recursos" / "tessdata" / "LEEME.txt", destino / "tessdata.txt")
    for paquete in importlib.metadata.distributions():
        for archivo in paquete.files or []:
            if ".dist-info" in str(archivo) and archivo.name.upper().startswith(("LICEN", "COPYING", "NOTICE")):
                carpeta = destino / f"{paquete.name}-{paquete.version}"
                carpeta.mkdir(exist_ok=True)
                shutil.copy(archivo.locate(), carpeta / archivo.name)


def main() -> None:
    iscc = buscar_iscc()
    crear_icono(BUILD / "icono.ico")
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--log-level", "WARN", "--distpath", BUILD / "programa",
                    "--workpath", BUILD / "trabajo", RAIZ / "instalador" / "gestor.spec"], cwd=RAIZ, check=True)
    comprobar(PROGRAMA / "GestorDocumental.exe")
    reunir_licencias(PROGRAMA / "licencias")
    subprocess.run([iscc, "/Qp", f"/DVersion={__version__}", RAIZ / "instalador" / "instalador.iss"], check=True)
    instalador = DIST / f"GestorDocumental-{__version__}-instalador.exe"
    with open(instalador, "rb") as f:
        huella = hashlib.file_digest(f, "sha256").hexdigest()
    instalado = sum(p.stat().st_size for p in PROGRAMA.rglob("*") if p.is_file())
    print(f"{instalador}\n{instalador.stat().st_size / 1e6:.0f} MB; instalado, {instalado / 1e6:.0f} MB\nSHA-256: {huella}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
