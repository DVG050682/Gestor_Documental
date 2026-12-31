"""Arranque del gestor documental."""
import sys

from PySide6.QtCore import QLibraryInfo, QLocale, QThreadPool, QTranslator
from PySide6.QtWidgets import QApplication

from gestor_documental.config import Configuracion, carpeta_datos
from gestor_documental.alerts.notification_manager import OPCION
from gestor_documental.errors import ErrorGestor
from gestor_documental.i18n import idioma, poner_idioma, tr
from gestor_documental.interface.common import avisar_error
from gestor_documental.interface.main_window import ESTILO, VentanaPrincipal
from gestor_documental.interface.notifier import avisar_y_salir
from gestor_documental.interface.settings_window import DialogoInicial
from gestor_documental.services import Servicios


REGIONES = {"es": (QLocale.Language.Spanish, "qtbase_es"), "en": (QLocale.Language.English, "qtbase_en"),
            "zh": (QLocale.Language.Chinese, "qtbase_zh_CN")}


class IdiomaQt:
    """Lo que escribe el propio Qt: «Sí», «No», los separadores decimales…"""

    def __init__(self, app: QApplication):
        self.app, self.traductor = app, None

    def aplicar(self) -> None:
        if self.traductor:
            self.app.removeTranslator(self.traductor)
        lengua, archivo = REGIONES[idioma()]
        QLocale.setDefault(QLocale(lengua))
        self.traductor = QTranslator()
        if self.traductor.load(archivo, QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
            self.app.installTranslator(self.traductor)


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Gestor documental inteligente")
    try:
        poner_idioma(Configuracion.cargar(carpeta_datos() / "config.json").idioma)
    except ErrorGestor:
        pass  # `iniciar` lo vuelve a leer y explica el problema
    qt = IdiomaQt(app)
    qt.aplicar()
    if OPCION in sys.argv and not avisar_y_salir(app, carpeta_datos()):
        return 0
    srv = Servicios(carpeta_datos())
    try:
        srv.iniciar()
    except Exception as e:
        avisar_error(None, e)
        return 1
    try:
        while not srv.configurado:
            dialogo = DialogoInicial(srv)
            dialogo.setStyleSheet(ESTILO)
            respuesta = dialogo.exec()
            if not respuesta:
                return 0
            qt.aplicar()
        return mostrar(app, srv, qt)
    finally:
        QThreadPool.globalInstance().waitForDone()
        srv.cerrar()


def mostrar(app: QApplication, srv: Servicios, qt: IdiomaQt) -> int:
    ventana = VentanaPrincipal(srv)
    ventana.show()
    while True:
        codigo = app.exec()
        if not ventana.otro_idioma:
            return codigo
        # Las lecturas que quedaran en marcha terminan con la ventana antigua todavía viva.
        QThreadPool.globalInstance().waitForDone()
        app.processEvents()
        poner_idioma(srv.config.idioma)
        qt.aplicar()
        anterior, ventana = ventana, VentanaPrincipal(srv)
        ventana.restoreGeometry(anterior.saveGeometry())
        ventana.abrir_pagina(tr("Configuración"))
        ventana.show()
        anterior.deleteLater()


if __name__ == "__main__":
    sys.exit(main())
