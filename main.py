"""Arranque del gestor documental."""
import sys

from PySide6.QtCore import QLibraryInfo, QLocale, QThreadPool, QTranslator
from PySide6.QtWidgets import QApplication

from gestor_documental.config import carpeta_datos
from gestor_documental.alerts.notification_manager import OPCION
from gestor_documental.interface.common import avisar_error
from gestor_documental.interface.main_window import ESTILO, VentanaPrincipal
from gestor_documental.interface.notifier import avisar_y_salir
from gestor_documental.interface.settings_window import DialogoInicial
from gestor_documental.services import Servicios


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Gestor documental inteligente")
    QLocale.setDefault(QLocale(QLocale.Language.Spanish))
    traductor = QTranslator()
    if traductor.load("qtbase_es", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(traductor)
    if OPCION in sys.argv and not avisar_y_salir(app, carpeta_datos()):
        return 0
    srv = Servicios(carpeta_datos())
    try:
        srv.iniciar()
    except Exception as e:
        avisar_error(None, e)
        return 1
    try:
        if not srv.configurado:
            dialogo = DialogoInicial(srv)
            dialogo.setStyleSheet(ESTILO)
            if not dialogo.exec():
                return 0
        ventana = VentanaPrincipal(srv)
        ventana.show()
        return app.exec()
    finally:
        QThreadPool.globalInstance().waitForDone()
        srv.cerrar()


if __name__ == "__main__":
    sys.exit(main())
