from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QCloseEvent, QDesktopServices
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QListWidget, QMainWindow, QProgressBar, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from ..errors import Cancelado
from ..i18n import idioma, mensaje, tr
from ..monitoring.folder_watcher import VigilanteCarpeta
from .alerts_window import PaginaAlertas
from .common import Tarea, avisar_error, boton, ejecutar, informar
from .document_window import PaginaDocumentos
from .duplicates_window import PaginaDuplicados
from .history_window import PaginaHistorial
from .home_window import PaginaInicio
from .inbox_window import PaginaEntrada
from .notifier import Avisador, icono
from .people_window import PaginaPersonas
from .recovery_window import PaginaRecuperacion
from .relations_window import PaginaRelaciones
from .reorganization_window import PaginaReorganizacion
from .search_window import PaginaBuscador
from .settings_window import PaginaConfiguracion
from .timeline_window import PaginaCronologia

DOCS = Path(__file__).resolve().parents[2] / "docs"
ESTILO = """
QWidget { font-family: 'Segoe UI', 'Microsoft YaHei UI'; font-size: 10pt; color: #1f2933; }
QMainWindow, QDialog, QStackedWidget { background: #f5f7fa; }
QListWidget#menu { background: #1f2d3d; color: #d9e2ec; border: none; outline: none; padding-top: 14px; }
QListWidget#menu::item { color: #d9e2ec; padding: 10px 18px; }
QListWidget#menu::item:selected { background: #2f6fde; color: white; }
QWidget#lateral { background: #1f2d3d; }
QPushButton#manual { background: #2b3d52; border: none; color: white; margin: 14px; }
QPushButton#manual:hover { background: #2f6fde; }
QLabel#titulo { font-size: 18pt; font-weight: 600; }
QLabel#subtitulo { font-size: 12pt; font-weight: 600; }
QLabel#cifra { font-size: 22pt; font-weight: 600; color: #2f6fde; }
QLabel#ayuda { color: #52606d; }
QLabel#aviso { background: #fff3cd; border: 1px solid #f0d58c; border-radius: 6px; padding: 10px; }
QFrame#tarjeta { background: white; border: 1px solid #dde3ea; border-radius: 8px; }
QTableWidget, QTreeWidget { background: white; alternate-background-color: #f8fafc; border: 1px solid #dde3ea;
    selection-background-color: #d6e4ff; selection-color: #1f2933; }
QTreeWidget::item { padding: 5px 0; }
QHeaderView::section { background: #eef2f6; border: none; padding: 6px; font-weight: 600; }
QPushButton { background: white; border: 1px solid #c3ccd6; border-radius: 6px; padding: 7px 14px; }
QPushButton:hover { background: #eef2f6; }
QPushButton:disabled { color: #9aa5b1; }
QPushButton[principal="true"] { background: #2f6fde; border-color: #2f6fde; color: white; }
QPushButton[principal="true"]:hover { background: #2559b8; }
QTextEdit, QPlainTextEdit { background: white; border: 1px solid #dde3ea; border-radius: 6px; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox { background: white; border: 1px solid #c3ccd6; border-radius: 6px; padding: 6px; }
"""


def ruta_manual() -> Path:
    return DOCS / ("MANUAL.html" if idioma() == "es" else f"MANUAL.{idioma()}.html")


class VentanaPrincipal(QMainWindow):
    origen_cambiado = Signal()

    def __init__(self, srv):
        super().__init__()
        self.srv = srv
        self._tareas: set[Tarea] = set()  # referencias vivas mientras se ejecutan
        self._principal: Tarea | None = None
        self.otro_idioma = False  # al cerrarse, `main` la vuelve a abrir en el idioma nuevo
        self.setWindowTitle(tr("Gestor documental inteligente"))
        self.setWindowIcon(icono())
        self.resize(1240, 780)
        self.setStyleSheet(ESTILO)

        paginas = [(tr("Inicio"), PaginaInicio(self)), (tr("Bandeja de entrada"), PaginaEntrada(self)),
                   (tr("Explorador documental"), PaginaDocumentos(self)),
                   (tr("Duplicados"), PaginaDuplicados(self)), (tr("Reorganización"), PaginaReorganizacion(self))]
        paginas += [(tr("Buscador inteligente"), PaginaBuscador(self)), (tr("Personas"), PaginaPersonas(self)),
                    (tr("Relaciones"), PaginaRelaciones(self)), (tr("Cronología"), PaginaCronologia(self)),
                    (tr("Alertas y vencimientos"), PaginaAlertas(self)),
                    (tr("Historial"), PaginaHistorial(self)), (tr("Recuperación y papelera"), PaginaRecuperacion(self)),
                    (tr("Configuración"), PaginaConfiguracion(self))]
        self.menu, self.pila = QListWidget(), QStackedWidget()
        self.menu.setObjectName("menu")
        lateral = QWidget()
        lateral.setObjectName("lateral")
        lateral.setFixedWidth(220)
        columna = QVBoxLayout(lateral)
        columna.setContentsMargins(0, 0, 0, 0)
        columna.addWidget(self.menu)
        self.manual = boton(tr("Manual de uso"), self._abrir_manual)
        self.manual.setObjectName("manual")
        columna.addWidget(self.manual)
        for titulo, pagina in paginas:
            self.menu.addItem(titulo)
            self.pila.addWidget(pagina)
        self.menu.currentRowChanged.connect(self._cambiar)
        centro = QWidget()
        caja = QHBoxLayout(centro)
        caja.setContentsMargins(0, 0, 0, 0)
        caja.setSpacing(0)
        caja.addWidget(lateral)
        caja.addWidget(self.pila)
        self.setCentralWidget(centro)

        self.actividad, self.barra = QLabel(), QProgressBar()
        self.actividad.setTextFormat(Qt.TextFormat.PlainText)
        self.barra.setRange(0, 0)
        self.barra.setFixedWidth(140)
        self.cancelar = QPushButton(tr("Cancelar"))
        self.cancelar.clicked.connect(lambda: self._principal and self._principal.cancelar())
        self.statusBar().addWidget(self.actividad, 1)
        self.statusBar().addPermanentWidget(self.barra)
        self.statusBar().addPermanentWidget(self.cancelar)
        self._ocupar(None)
        # El vigilante trabaja en otro hilo: la señal lleva el aviso al hilo gráfico.
        self.origen_cambiado.connect(self._origen_cambiado, Qt.ConnectionType.QueuedConnection)
        self.vigilante = VigilanteCarpeta(self.origen_cambiado.emit)
        self.vigilar()
        self.menu.setCurrentRow(0)
        self.avisador = Avisador(self)
        QTimer.singleShot(4000, self, self._al_abrir)

    def _al_abrir(self) -> None:
        """Lo que se hace solo, con la ventana ya abierta: avisar y poner al día la copia de los documentos."""
        self.avisador.mirar()
        copia = self.srv.copia_documentos

        def fin(r):
            if r and r.problemas:
                self.srv.avisos.append(tr(t"La copia de los documentos ha terminado con {len(r.problemas)} problemas. Ábrela en «Recuperación "
                                       t"y papelera» y pulsa «Copiar ahora» para verlos."))
        self.en_segundo_plano(lambda t: copia.copiar(cancelado=t.cancelada) if copia.toca() else None, fin, silenciosa=True,
                              al_cancelar=lambda: None,
                              al_fallar=lambda e: self.srv.avisos.append(tr(t"No se ha podido copiar los documentos: {mensaje(e)}")))

    def abrir_pagina(self, titulo: str) -> None:
        self.menu.setCurrentRow(next(i for i in range(self.menu.count()) if self.menu.item(i).text() == titulo))

    def cambiar_idioma(self) -> None:
        self.otro_idioma = True
        self.otro_idioma = self.close()

    def vigilar(self) -> None:
        if self.srv.config.vigilar_origen:
            self.vigilante.iniciar(Path(self.srv.config.carpeta_origen))
        else:
            self.vigilante.detener()

    def _origen_cambiado(self) -> None:
        if isinstance(self.pila.currentWidget(), PaginaEntrada) and not self._principal:
            self.pila.currentWidget().sincronizar()

    def _abrir_manual(self) -> None:
        manual = ruta_manual()
        if not manual.is_file() or not QDesktopServices.openUrl(QUrl.fromLocalFile(str(manual))):
            informar(self, tr(t"No se ha podido abrir el manual. Debería estar en {manual}"))

    def _cambiar(self, indice: int) -> None:
        try:
            self.pila.currentWidget().salir()
            self.pila.setCurrentIndex(indice)
            self.pila.currentWidget().refrescar()
        except Exception as e:
            avisar_error(self, e)

    @property
    def ocupada(self) -> bool:
        return self._principal is not None

    def mostrar_error(self, e: object) -> None:
        avisar_error(self, e)

    def _ocupar(self, tarea: Tarea | None, cancelable: bool = False) -> None:
        self._principal = tarea
        self.centralWidget().setEnabled(tarea is None)
        self.barra.setVisible(tarea is not None)
        self.cancelar.setVisible(tarea is not None and cancelable)
        self.actividad.setText(tr("Trabajando…") if tarea else tr("Listo"))

    def en_segundo_plano(self, funcion: Callable, al_terminar: Callable, *, al_fallar: Callable | None = None,
                         al_cancelar: Callable | None = None, cancelable: bool = False, silenciosa: bool = False) -> None:
        """Ejecuta `funcion(tarea)` fuera del hilo gráfico.

        Las operaciones van de una en una; las `silenciosa` son lecturas que no bloquean la ventana.
        """
        if not silenciosa and self._principal:
            return
        tarea = Tarea(funcion)
        self._tareas.add(tarea)

        def cerrar():
            self._tareas.discard(tarea)
            if not silenciosa:
                self._ocupar(None)

        def bien(resultado):
            cerrar()
            al_terminar(resultado)

        def mal(e):
            cerrar()
            if isinstance(e, Cancelado):
                if al_cancelar:
                    al_cancelar()
                if not silenciosa:
                    informar(self, mensaje(e))
            elif al_fallar:
                al_fallar(e)
            elif not silenciosa:
                avisar_error(self, e)
        # Con un receptor QObject, Qt entrega la señal en el hilo gráfico.
        cola = Qt.ConnectionType.QueuedConnection
        tarea.senales.terminado.connect(bien, cola)
        tarea.senales.fallo.connect(mal, cola)
        if not silenciosa:
            tarea.senales.progreso.connect(lambda n, t: self.actividad.setText(mensaje(t)), cola)
            self._ocupar(tarea, cancelable)
        ejecutar(tarea)

    def closeEvent(self, evento: QCloseEvent) -> None:
        if self._principal:
            informar(self, tr("Hay una operación en curso. Espera a que termine o cancélala antes de cerrar."))
            evento.ignore()
        else:
            self.pila.currentWidget().salir()
            self.vigilante.detener()
            self.avisador.cerrar()
            for tarea in self._tareas:  # las silenciosas se retoman la próxima vez
                tarea.cancelar()
