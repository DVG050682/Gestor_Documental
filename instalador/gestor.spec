# Receta de PyInstaller. No se usa a mano: la llama construir.py.
import sys
from pathlib import Path

from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct,
                                                 VSVersionInfo)

RAIZ = Path(SPECPATH).parent
sys.path.insert(0, str(RAIZ))
from gestor_documental import __version__  # noqa: E402

PAQUETE = RAIZ / "gestor_documental"
numeros = tuple(int(n) for n in __version__.split("."))
version = VSVersionInfo(
    ffi=FixedFileInfo(filevers=numeros, prodvers=numeros),
    kids=[StringFileInfo([StringTable("0C0A04B0", [
              StringStruct("FileDescription", "Gestor documental inteligente"), StringStruct("ProductName", "Gestor documental inteligente"),
              StringStruct("FileVersion", __version__), StringStruct("ProductVersion", __version__),
              StringStruct("OriginalFilename", "GestorDocumental.exe")])]),
          VarFileInfo([VarStruct("Translation", [0x0C0A, 1200])])])

a = Analysis(
    [str(RAIZ / "main.py")], pathex=[str(RAIZ)],
    # Se leen como archivos, en el mismo sitio relativo que en el código fuente.
    datas=[(str(RAIZ / "docs" / "*.html"), "docs"), (str(RAIZ / "docs" / "imagenes"), "docs/imagenes"),
           (str(PAQUETE / "recursos"), "gestor_documental/recursos"),
           (str(PAQUETE / "database" / "migrations" / "*.py"), "gestor_documental/database/migrations"),
           (str(PAQUETE / "database" / "migrations" / "versions" / "*.py"), "gestor_documental/database/migrations/versions")],
    # Se cargan por su nombre y PyInstaller no los ve.
    hiddenimports=[f"gestor_documental.ai.{p}_provider" for p in ("anthropic", "openai", "gemini")]
                  + ["keyring.backends.Windows", "logging.config", "sqlalchemy.dialects.sqlite"],
    # PyMuPDF los instala para funciones que aquí no se usan (análisis de maquetación): más de 150 MB.
    excludes=["onnxruntime", "numpy", "networkx", "pymupdf4llm", "pymupdf.layout", "psutil", "yaml", "tabulate", "tkinter", "PIL", "pytest",
              "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtNetwork", "PySide6.QtOpenGL"])

SOBRAN = ("opengl32sw", "Qt6Quick", "Qt6Qml", "Qt6Pdf", "Qt6OpenGL", "Qt6VirtualKeyboard", "Qt6Network")
IDIOMAS_QT = ("qtbase_es", "qtbase_en", "qtbase_zh_CN")


def hace_falta(destino: str) -> bool:
    ruta = Path(destino)
    if "translations" in ruta.parts and ruta.suffix == ".qm":
        return ruta.stem in IDIOMAS_QT
    # De PyMuPDF sobran los modelos de maquetación y los archivos para compilar contra él.
    return not ruta.name.startswith(SOBRAN) and not {"layout", "mupdf-devel"} & set(ruta.parts[1:2])


a.binaries = [x for x in a.binaries if hace_falta(x[0])]
a.datas = [x for x in a.datas if hace_falta(x[0])]
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="GestorDocumental", console=False, upx=False, version=version,
          icon=str(RAIZ / "build" / "icono.ico"))
COLLECT(exe, a.binaries, a.datas, name="GestorDocumental", upx=False)
