"""Notificaciones locales de Windows. No sale nada del equipo."""
from __future__ import annotations

import logging

from PySide6.QtCore import QObject, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from ..alerts.notification_manager import consultar, redactar
from ..i18n import mensaje, tr

log = logging.getLogger(__name__)
HORA = 60 * 60 * 1000


def dibujar_icono(lado: int = 64) -> QPixmap:
    mapa = QPixmap(lado, lado)
    mapa.fill(Qt.GlobalColor.transparent)
    p = QPainter(mapa)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(lado / 64, lado / 64)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#2f6fde"))
    p.drawRoundedRect(4, 4, 56, 56, 12, 12)
    p.setPen(QColor("white"))
    p.setFont(QFont("Segoe UI", 28, QFont.Weight.Bold))
    p.drawText(QRect(0, 0, 64, 62), Qt.AlignmentFlag.AlignCenter, "G")
    p.end()
    return mapa


def icono() -> QIcon:
    return QIcon(dibujar_icono())


class Avisador(QObject):
    """Con el programa abierto: mira al empezar y cada hora."""

    def __init__(self, ventana):
        super().__init__(ventana)
        self.ventana, self.srv = ventana, ventana.srv
        self.bandeja = QSystemTrayIcon(icono(), self)
        self.bandeja.setToolTip(tr("Gestor documental"))
        self.bandeja.messageClicked.connect(self._pulsado)
        self.bandeja.activated.connect(lambda _: self._pulsado())
        self.reloj = QTimer(self, interval=HORA)
        self.reloj.timeout.connect(self.mirar)
        self.reloj.start()

    def mirar(self) -> None:
        try:
            if not self.srv.config.notificaciones or not QSystemTrayIcon.isSystemTrayAvailable():
                return
            if (avisos := self.srv.alertas.por_avisar()):
                self.bandeja.show()
                self.bandeja.showMessage(*map(mensaje, redactar(avisos)), icono(), 15000)
                self.srv.alertas.avisadas(avisos)
        except Exception as e:  # un aviso no puede interrumpir el trabajo; en «Alertas» siguen estando
            log.error("No se ha podido avisar: %s", type(e).__name__)

    def _pulsado(self) -> None:
        self.ventana.setWindowState(self.ventana.windowState() & ~Qt.WindowState.WindowMinimized)
        self.ventana.raise_()
        self.ventana.activateWindow()
        if not self.ventana.ocupada:
            self.ventana.abrir_pagina(tr("Alertas y vencimientos"))

    def cerrar(self) -> None:
        self.reloj.stop()
        self.bandeja.hide()


def avisar_y_salir(app: QApplication, datos) -> bool:
    """Arranque con Windows. True si el usuario ha pulsado el aviso y quiere abrir el programa."""
    app.setQuitOnLastWindowClosed(False)
    intentos, abrir = [0], [False]
    bandeja = QSystemTrayIcon(icono())
    bandeja.setToolTip(tr("Gestor documental: vencimientos"))

    def pulsado(*_):
        abrir[0] = True
        app.quit()
    bandeja.messageClicked.connect(pulsado)
    bandeja.activated.connect(pulsado)

    def mirar():
        # Al iniciar sesión la barra de tareas puede tardar en estar lista.
        if not QSystemTrayIcon.isSystemTrayAvailable():
            intentos[0] += 1
            return QTimer.singleShot(5000, mirar) if intentos[0] < 12 else app.quit()
        try:
            avisos = consultar(datos)
        except Exception:
            avisos = []  # al abrir el programa se verá el motivo
        if not avisos:
            return app.quit()
        bandeja.show()
        bandeja.showMessage(*map(mensaje, redactar(avisos)), icono(), 15000)
        QTimer.singleShot(60000, app.quit)
    QTimer.singleShot(0, mirar)
    app.exec()
    bandeja.hide()
    app.setQuitOnLastWindowClosed(True)
    return abrir[0]
