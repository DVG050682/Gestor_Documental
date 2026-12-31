"""Anchos de columna: automáticos según el contenido hasta que el usuario los cambia; entonces mandan los suyos."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt, QTimer
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QMenu

MARGEN = 14
MAXIMO = 380  # un nombre muy largo no debe echar fuera de la vista a las demás columnas
MINIMO = 45

from ..i18n import tr


class Columnas(QObject):
    """Ninguna columna se estira sola al mover otra. Lo que no cabe se ve con la barra horizontal."""

    def __init__(self, vista, ancha: int = 0):
        super().__init__(vista)
        self.vista, self.ancha = vista, ancha
        self.cabecera: QHeaderView = vista.horizontalHeader() if hasattr(vista, "horizontalHeader") else vista.header()
        self._propio = self._restaurado = self.del_usuario = False
        self._naturales: list[int] = []
        self.cabecera.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.cabecera.setStretchLastSection(False)
        self.cabecera.setSectionsMovable(False)
        self.cabecera.setMinimumSectionSize(MINIMO)
        vista.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        vista.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._guardar = QTimer(self, singleShot=True, interval=400)
        self._guardar.timeout.connect(self.guardar)
        self.cabecera.sectionResized.connect(self._cambiada)
        self.cabecera.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.cabecera.customContextMenuRequested.connect(self._menu)
        vista.viewport().installEventFilter(self)

    # --- automático -------------------------------------------------------------------
    def eventFilter(self, objeto, evento) -> bool:
        if evento.type() == QEvent.Type.Show:
            self.contenido()
        elif evento.type() == QEvent.Type.Resize and evento.size().width() != evento.oldSize().width():
            self._repartir()
        return False

    def contenido(self) -> None:
        """Se llama al cambiar los datos."""
        self._restaurar()
        if not self.del_usuario:
            self._naturales = [max(self.vista.sizeHintForColumn(i) + MARGEN, self.cabecera.sectionSizeHint(i))
                               for i in range(self.cabecera.count())]
            self._repartir()

    def _repartir(self) -> None:
        if self.del_usuario or not self._naturales:
            return
        anchos = [min(n, MAXIMO) for n in self._naturales]
        libre = self.vista.viewport().width() - sum(anchos)
        for i, natural in enumerate(self._naturales):  # primero, lo que se había recortado
            extra = max(0, min(libre, natural - anchos[i]))
            anchos[i] += extra
            libre -= extra
        anchos[self.ancha] += max(0, libre)
        self._poner(anchos)

    def _poner(self, anchos: list[int]) -> None:
        self._propio = True
        for i, ancho in enumerate(anchos):
            self.cabecera.resizeSection(i, ancho)
        self._propio = False

    # --- a gusto del usuario ----------------------------------------------------------
    def _cambiada(self, *_) -> None:
        if not self._propio:
            self.del_usuario = True
            self._guardar.start()

    def _menu(self, punto) -> None:
        menu = QMenu(self.cabecera)
        menu.addAction(tr("Ver todo el texto de las columnas")).triggered.connect(self.completas)
        menu.addAction(tr("Volver al ancho automático")).triggered.connect(self.automatico)
        menu.exec(self.cabecera.mapToGlobal(punto))

    def completas(self) -> None:
        self._poner([max(self.vista.sizeHintForColumn(i) + MARGEN, self.cabecera.sectionSizeHint(i))
                     for i in range(self.cabecera.count())])
        self._cambiada()

    def automatico(self) -> None:
        self.del_usuario = False
        self.contenido()
        self.guardar()

    # --- recordar ---------------------------------------------------------------------
    def _config(self):
        for w in (self.vista.window(), self.vista):
            if srv := getattr(w, "srv", None):
                return srv.config
        return None

    @property
    def _clave(self) -> str:
        modelo = self.vista.model()
        return "|".join(str(modelo.headerData(i, Qt.Orientation.Horizontal)) for i in range(self.cabecera.count()))

    def _restaurar(self) -> None:
        if self._restaurado or (config := self._config()) is None:
            return
        self._restaurado = True
        anchos = config.columnas.get(self._clave)
        if (isinstance(anchos, list) and len(anchos) == self.cabecera.count()
                and all(type(a) is int and MINIMO <= a <= 5000 for a in anchos)):
            self._poner(anchos)
            self.del_usuario = True

    def guardar(self) -> None:
        self._guardar.stop()
        if (config := self._config()) is None:
            return
        self._restaurado = True
        if self.del_usuario:
            config.columnas[self._clave] = [self.cabecera.sectionSize(i) for i in range(self.cabecera.count())]
        else:
            config.columnas.pop(self._clave, None)
        try:
            config.guardar()
        except OSError:
            pass  # solo se perderían los anchos para la próxima vez
