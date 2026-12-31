"""Autocomprobación del programa ya empaquetado: `GestorDocumental.exe --comprobar informe.txt`.

La usa `instalador/construir.py` antes de crear el instalador. Trabaja con documentos ficticios en una carpeta temporal: no abre
la biblioteca del usuario, no lee sus claves y no se conecta a ningún sitio.
"""
from __future__ import annotations

import sys
import tempfile
import time
import traceback
from datetime import date, timedelta
from pathlib import Path

from . import __version__

OPCION = "--comprobar"


def _documentos(origen: Path) -> dict[str, str]:
    """Un documento ficticio de cada formato, con la palabra que después hay que encontrar dentro."""
    import docx
    import openpyxl
    import pymupdf

    caduca = f"{date.today() + timedelta(days=40):%d/%m/%Y}"
    pdf = pymupdf.open()
    pdf.new_page().insert_text((60, 90), f"Poliza ficticia ZAFIRO. La poliza vence el {caduca}.", fontsize=12)
    pdf.save(origen / "poliza hogar.pdf")
    pdf.close()

    escaneo = pymupdf.open()
    pagina = escaneo.new_page(width=420, height=300)
    for i, linea in enumerate(("CERTIFICADO FICTICIO DE PRUEBA", "Se certifica que la palabra secreta", "de este documento es ESMERALDA",
                               "y que no contiene datos reales")):
        pagina.insert_text((30, 70 + 40 * i), linea, fontsize=18)
    pagina.set_rotation(90)  # como una foto hecha de lado
    pagina.get_pixmap(dpi=200).save(origen / "certificado escaneado.png")
    escaneo.close()

    carta = docx.Document()
    carta.add_paragraph("Carta ficticia. Referencia TOPACIO.")
    carta.save(origen / "carta.docx")
    libro = openpyxl.Workbook()
    libro.active.append(["Gasto ficticio", "AMATISTA", 12.5])
    libro.save(origen / "gastos.xlsx")
    (origen / "nota.txt").write_text("Nota ficticia sobre el RUBI", "utf-8")
    return {"zafiro": "poliza hogar.pdf", "esmeralda": "certificado escaneado.png", "topacio": "carta.docx",
            "amatista": "gastos.xlsx", "rubi": "nota.txt"}


def _motor(raiz: Path):
    from .services import Servicios
    origen, biblioteca, externa = raiz / "entrada", raiz / "biblioteca", raiz / "externa"
    for carpeta in (origen, externa):
        carpeta.mkdir()
    palabras = _documentos(origen)
    srv = Servicios(raiz / "datos")
    srv.iniciar()
    try:
        srv.configurar(origen, biblioteca)
        r = srv.organizador.incorporar(sorted(origen.iterdir()), "11_DOCUMENTACION_GENERAL/Prueba", copiar=True)
        assert len(r.correctas) == len(palabras) and not r.errores, r.errores
        assert len(list(origen.iterdir())) == len(palabras), "falta algún original"
        srv.buscador.leer_pendientes()
        for palabra, archivo in palabras.items():
            hallados = [x.ficha.nombre for x in srv.buscador.buscar(palabra).resultados]
            assert hallados == [archivo], f"«{palabra}» debería estar en {archivo} y sale en {hallados}"
        srv.alertas.detectar()
        assert [a.fecha for a in srv.alertas.listar()] == [date.today() + timedelta(days=40)], "no se ha leído el vencimiento"
        srv.copias.crear()
        srv.copia_documentos.elegir(externa)
        assert not srv.copia_documentos.copiar().problemas
        srv.recuperacion.deshacer(r.correctas[0])
        assert len(srv.organizador.listar()[0]) == len(palabras) - 1
        assert srv.recuperacion.revisar().correcto
        _pantallas(srv)
    finally:
        srv.cerrar()


def _pantallas(srv) -> None:
    from PySide6.QtCore import QLibraryInfo
    from PySide6.QtWidgets import QApplication

    from .i18n import IDIOMAS, idioma, poner_idioma
    from .interface.main_window import VentanaPrincipal, ruta_manual
    anterior = idioma()
    traducciones = Path(QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))
    for archivo in ("qtbase_es.qm", "qtbase_zh_CN.qm"):
        assert (traducciones / archivo).is_file(), f"falta {archivo}"
    try:
        for codigo in IDIOMAS:
            poner_idioma(codigo)
            assert ruta_manual().is_file(), f"falta {ruta_manual()}"
            ventana = VentanaPrincipal(srv)
            errores = []
            ventana.mostrar_error = errores.append
            for i in range(ventana.menu.count()):
                ventana.menu.setCurrentRow(i)
                limite = time.monotonic() + 30
                while ventana._tareas and time.monotonic() < limite:
                    QApplication.processEvents()
                    time.sleep(.01)
                assert not ventana._tareas, f"la pantalla {i} no termina de cargarse"
            assert not errores, errores
            ventana.close()
            ventana.deleteLater()
            QApplication.processEvents()
    finally:
        poner_idioma(anterior)


def _claves() -> None:
    import keyring
    almacen = type(keyring.get_keyring())
    assert "Windows" in almacen.__module__, f"no se usa el almacén de Windows, sino {almacen}"


def _proveedores() -> None:
    from .ai.ai_manager import PROVEEDORES, crear_proveedor
    for nombre in PROVEEDORES:
        crear_proveedor(nombre, "clave-ficticia", "modelo-ficticio")


def comprobar(informe: Path) -> int:
    lineas, fallos = [f"Gestor documental {__version__} · {'empaquetado' if getattr(sys, 'frozen', False) else 'código fuente'}"], 0

    def motor():
        with tempfile.TemporaryDirectory(prefix="gestor-comprobar-", ignore_cleanup_errors=True) as t:
            _motor(Path(t).resolve())
    for nombre, prueba in (("Almacén de claves", _claves), ("Proveedores de IA", _proveedores),
                           ("Documentos, búsqueda, copias y pantallas", motor)):
        inicio = time.monotonic()
        try:
            prueba()
            lineas.append(f"CORRECTO  {nombre} ({time.monotonic() - inicio:.1f} s)")
        except Exception:
            fallos += 1
            lineas.append(f"FALLO     {nombre}\n{traceback.format_exc()}")
    informe.write_text("\n".join(lineas) + "\n", "utf-8")
    return 1 if fallos else 0
