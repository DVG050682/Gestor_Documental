"""Vista previa del documento elegido, al lado de la lista."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QCheckBox, QFrame, QLabel, QScrollArea, QSplitter, QVBoxLayout, QWidget

from ..documents.document_reader import previa
from ..i18n import mensaje, tr
from .common import texto

ANCHO = 900  # se dibuja con detalle y se reduce al panel, para que al ensancharlo se lea
VACIA = "Selecciona un documento para verlo aquí."


class VistaPrevia(QScrollArea):
    """`elegidos` devuelve [(nombre, ruta)] de lo que hay que enseñar; dos como máximo."""

    def __init__(self, ventana, elegidos: Callable[[], list[tuple[str, Path]]]):
        super().__init__(widgetResizable=True)
        self.ventana, self.elegidos = ventana, elegidos
        self._turno = 0
        self._imagenes: list[tuple[QLabel, QPixmap]] = []
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setMinimumWidth(200)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)  # si apareciera y desapareciera, la imagen bailaría
        self._vaciar()

    def _vaciar(self) -> None:
        self._imagenes = []
        contenido = QWidget()
        self._caja = QVBoxLayout(contenido)
        self._aviso = texto(tr(VACIA))
        self._caja.addWidget(self._aviso)
        self._caja.addStretch()
        self.setWidget(contenido)

    def mirar(self) -> None:
        """Se conecta al cambio de selección. Si se cambia deprisa, solo se dibuja lo último."""
        self._turno += 1
        turno = self._turno
        self._vaciar()
        if self.isHidden():
            return
        try:
            archivos = self.elegidos()[:2]
        except Exception as e:
            self._aviso.setText(mensaje(e))
            return
        if not archivos:
            return
        self._aviso.setText(tr("Cargando…"))
        self.ventana.en_segundo_plano(
            lambda t: [(n, previa(r, ANCHO)) for n, r in archivos if turno == self._turno],
            lambda vistas: self._mostrar(vistas) if turno == self._turno else None, silenciosa=True,
            al_fallar=lambda e: self._aviso.setText(tr("No se puede mostrar.")) if turno == self._turno else None)

    def _mostrar(self, vistas: list[tuple[str, bytes | str]]) -> None:
        self._vaciar()
        self._aviso.hide()
        for nombre, vista in vistas:
            titulo = texto(nombre)
            titulo.setMinimumWidth(1)
            lugar = texto("" if isinstance(vista, bytes) else tr(vista))
            self._caja.insertWidget(self._caja.count() - 1, titulo)
            self._caja.insertWidget(self._caja.count() - 1, lugar)
            if isinstance(vista, bytes):
                mapa = QPixmap()
                mapa.loadFromData(vista)
                self._imagenes.append((lugar, mapa))
        self._ajustar()

    def _ajustar(self) -> None:
        ancho = max(50, self.viewport().width() - 24)
        for lugar, mapa in self._imagenes:
            lugar.setPixmap(mapa.scaledToWidth(min(ancho, mapa.width()), Qt.TransformationMode.SmoothTransformation))

    def resizeEvent(self, evento) -> None:
        super().resizeEvent(evento)
        self._ajustar()


class _Casilla(QCheckBox):
    """Muestra u oculta el panel. La elección vale para todas las pantallas y se recuerda."""

    def __init__(self, panel: VistaPrevia, config):
        super().__init__(tr("Vista previa"))
        self.panel, self.config = panel, config
        self.setChecked(config.vista_previa)
        panel.setVisible(config.vista_previa)
        self.toggled.connect(self._cambiar)

    def showEvent(self, evento) -> None:
        super().showEvent(evento)
        self.setChecked(self.config.vista_previa)

    def _cambiar(self, ver: bool) -> None:
        self.panel.setVisible(ver)
        self.panel.mirar()
        if self.config.vista_previa != ver:
            self.config.vista_previa = ver
            try:
                self.config.guardar()
            except OSError:
                pass


def con_vista(lista, ventana, elegidos) -> tuple[QSplitter, QCheckBox, VistaPrevia]:
    """La lista con el panel a su derecha, y la casilla para ocultarlo."""
    panel = VistaPrevia(ventana, elegidos)
    divisor = QSplitter(Qt.Orientation.Horizontal)
    divisor.addWidget(lista)
    divisor.addWidget(panel)
    divisor.setSizes([700, 270])
    divisor.setStretchFactor(0, 1)
    divisor.setChildrenCollapsible(False)
    lista.itemSelectionChanged.connect(panel.mirar)
    return divisor, _Casilla(panel, ventana.srv.config), panel
