"""Piezas compartidas de la interfaz: tareas en segundo plano, tablas y diálogos."""
from __future__ import annotations

import logging
import os
import re
import subprocess
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from threading import Event
from typing import Callable

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QHBoxLayout, QLabel, QMessageBox,
                               QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..errors import ErrorGestor
from ..i18n import mensaje, tr
from ..security.recovery_manager import ResultadoLote
from .columns import Columnas

log = logging.getLogger(__name__)
# Abrir un documento nunca debe ejecutar un programa por accidente.
EJECUTABLES = {".exe", ".bat", ".cmd", ".com", ".msi", ".ps1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh",
               ".scr", ".lnk", ".hta", ".reg", ".pif", ".url", ".jar", ".cpl", ".msc", ".scf", ".py", ".pyw"}


class _Senales(QObject):
    progreso = Signal(int, str)
    terminado = Signal(object)
    fallo = Signal(object)


class Tarea(QRunnable):
    def __init__(self, funcion: Callable):
        super().__init__()
        self.setAutoDelete(False)
        self.funcion, self.senales, self._cancelar = funcion, _Senales(), Event()

    def cancelar(self) -> None:
        self._cancelar.set()

    def cancelada(self) -> bool:
        return self._cancelar.is_set()

    def progreso(self, n: int, texto: str) -> None:
        self.senales.progreso.emit(n, texto)

    def run(self) -> None:
        try:
            resultado = self.funcion(self)
        except Exception as e:
            if not isinstance(e, ErrorGestor):
                log.error("Error inesperado en tarea: %s", type(e).__name__)
            self.senales.fallo.emit(e)
        else:
            self.senales.terminado.emit(resultado)


class Pagina(QWidget):
    """Página de la ventana principal. `refrescar` se llama al mostrarla."""

    def __init__(self, ventana, titulo: str, ayuda: str = ""):
        super().__init__()
        self.ventana, self.srv = ventana, ventana.srv
        self.caja = QVBoxLayout(self)
        self.caja.setContentsMargins(28, 24, 28, 20)
        self.caja.setSpacing(12)
        etiqueta = QLabel(titulo)
        etiqueta.setObjectName("titulo")
        self.caja.addWidget(etiqueta)
        if ayuda:
            self.caja.addWidget(texto(ayuda))

    def refrescar(self) -> None:
        pass

    def salir(self) -> None:
        """Se llama al dejar la página o cerrar la ventana."""


def texto(contenido: str, nombre: str = "ayuda") -> QLabel:
    etiqueta = QLabel(contenido)
    etiqueta.setObjectName(nombre)
    etiqueta.setTextFormat(Qt.TextFormat.PlainText)  # los nombres de archivo no son HTML
    etiqueta.setWordWrap(True)
    return etiqueta


def boton(rotulo: str, accion: Callable, principal: bool = False) -> QPushButton:
    b = QPushButton(rotulo)
    b.setProperty("principal", principal)
    b.clicked.connect(lambda: accion())
    return b


def fila(*elementos) -> QHBoxLayout:
    caja = QHBoxLayout()
    for e in elementos:
        caja.addStretch() if e is None else caja.addWidget(e)
    return caja


class Valor(str):
    """Texto de una celda que se ordena por otro dato: una fecha por su día, un tamaño por sus bytes."""

    def __new__(cls, contenido: str, clave, primero_mayor: bool = False):
        v = super().__new__(cls, contenido)
        v.clave, v.primero_mayor = clave, primero_mayor
        return v


def _clave_orden(valor: str):
    """Como en Windows: sin distinguir mayúsculas ni tildes, y «2» antes que «10»."""
    if isinstance(valor, Valor):
        return valor.clave
    plano = "".join(c for c in unicodedata.normalize("NFKD", valor.casefold()) if not unicodedata.combining(c))
    return [(0, int(t), "") if t.isdecimal() else (1, 0, t) for t in re.split(r"(\d+)", plano) if t]


class Tabla(QTableWidget):
    """Tabla de solo lectura; cada fila lleva asociado un dato."""

    def __init__(self, columnas: list[str], ancha: int = 0):
        super().__init__(0, len(columnas))
        self.setHorizontalHeaderLabels(columnas)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.setTextElideMode(Qt.TextElideMode.ElideMiddle)  # en una ruta importan ambos extremos
        self.verticalHeader().hide()
        self.columnas = Columnas(self, ancha)

        self._filas: list[tuple[object, list[str]]] = []
        self.orden: tuple[int, bool] | None = None  # (columna, descendente)
        self.maximo: int | None = None

    def ordenable(self, al_cambiar: Callable | None = None, orden: tuple[int, bool] | None = None) -> None:
        """Permite ordenar con un clic en el título. Si no hay `orden` inicial, el tercer clic vuelve al de partida."""
        self._inicial, self.orden = orden, orden
        self._al_cambiar = al_cambiar or self._reordenar
        cabecera = self.horizontalHeader()
        cabecera.setSectionsClickable(True)
        cabecera.setHighlightSections(False)
        cabecera.sectionClicked.connect(self._pulsada)
        for i in range(self.columnCount()):
            self.horizontalHeaderItem(i).setToolTip(tr("Clic para ordenar por esta columna; otro clic invierte el orden"))
        self._flecha()

    def _pulsada(self, columna: int) -> None:
        # En fechas y tamaños interesa primero lo más reciente o lo más grande.
        primero = any(isinstance(v[columna], Valor) and v[columna].primero_mayor for _, v in self._filas[:200])
        if self.orden is None or self.orden[0] != columna:
            self.orden = (columna, primero)
        elif self.orden[1] == primero or self._inicial:
            self.orden = (columna, not self.orden[1])
        else:
            self.orden = None
        self._flecha()
        self._al_cambiar()

    def _flecha(self) -> None:
        cabecera = self.horizontalHeader()
        cabecera.setSortIndicatorShown(self.orden is not None)
        if self.orden:
            cabecera.setSortIndicator(self.orden[0], Qt.SortOrder.DescendingOrder if self.orden[1]
                                      else Qt.SortOrder.AscendingOrder)

    def _reordenar(self) -> None:
        elegidos = set(self.elegidos())
        self.blockSignals(True)
        self.llenar(self._filas)
        self.seleccionar(elegidos)
        self.blockSignals(False)

    def seleccionar(self, datos: set) -> None:
        modo = self.selectionMode()
        self.setSelectionMode(self.SelectionMode.MultiSelection)
        for i in range(self.rowCount()):
            if self.item(i, 0).data(Qt.ItemDataRole.UserRole) in datos:
                self.selectRow(i)
        self.setSelectionMode(modo)

    def _ordenadas(self, filas: list) -> list:
        if not self.orden:
            return filas
        columna, descendente = self.orden
        con = [f for f in filas if f[1][columna]]  # lo que no tiene dato va siempre al final
        con.sort(key=lambda f: _clave_orden(f[1][columna]), reverse=descendente)
        return con + [f for f in filas if not f[1][columna]]

    def llenar(self, filas: list[tuple[object, list[str]]]) -> None:
        self._filas = filas
        filas = self._ordenadas(filas)[:self.maximo]
        self.clearSelection()
        self.setRowCount(len(filas))
        for i, (dato, valores) in enumerate(filas):
            for j, valor in enumerate(valores):
                celda = QTableWidgetItem(str(valor))
                celda.setToolTip(str(valor))
                if j == 0:
                    celda.setData(Qt.ItemDataRole.UserRole, dato)
                self.setItem(i, j, celda)
        self.columnas.contenido()

    def elegidos(self) -> list:
        filas = sorted(i.row() for i in self.selectionModel().selectedRows())
        return [self.item(f, 0).data(Qt.ItemDataRole.UserRole) for f in filas]


def rotulo(codigo: str) -> str:
    """Tipo o estado de operación tal como se enseña al usuario."""
    con_tilde = codigo.removesuffix("CION") + "CIÓN" if codigo.endswith("CION") else codigo
    return tr({"EDICION": "Datos corregidos", "CARPETA": "Carpeta vacía retirada", "REVISION": "En revisión",
               "REVERSION": "Reversión"}.get(codigo, con_tilde.capitalize()))


def fecha(valor) -> str:
    return Valor(valor.replace(tzinfo=timezone.utc).astimezone().strftime("%d/%m/%Y %H:%M"), valor, True) if valor else ""


def cuantos(n: int, uno: str, varios: str) -> str:
    return f"{n} {uno if n == 1 else varios}"


def dia(valor) -> str:
    if isinstance(valor, datetime):  # los momentos se guardan en hora universal; las fechas de documento no tienen hora
        valor = valor.replace(tzinfo=timezone.utc).astimezone()
    return Valor(f"{valor:%d/%m/%Y}", valor, True) if valor else ""


def tamano(n: int) -> str:
    total = n
    for unidad in ("B", "KB", "MB"):
        if n < 1024:
            return Valor(f"{n:.0f} {unidad}", total, True)
        n /= 1024
    return Valor(f"{n:.1f} GB", total, True)


def informar(padre, contenido: str, titulo: str = "Gestor documental") -> None:
    QMessageBox.information(padre, tr(titulo), contenido)


def avisar_error(padre, error: object) -> None:
    if isinstance(error, (ErrorGestor, OSError)):
        contenido = mensaje(error)
    else:
        contenido = tr(t"Error inesperado ({type(error).__name__}). El detalle técnico está en el registro.")
    QMessageBox.warning(padre, tr("No se ha podido completar"), contenido)


def confirmar(padre, pregunta: str, titulo: str = "Confirmar") -> bool:
    si, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No
    return QMessageBox.warning(padre, tr(titulo), pregunta, si | no, no) == si


def resumir(padre, r: ResultadoLote, verbo: str) -> None:
    if r.errores:
        lista = "\n".join(f"• {mensaje(e)}" for e in r.errores[:10])
        resto = tr(t"\n… y {len(r.errores) - 10} más (ver Historial)") if len(r.errores) > 10 else ""
        QMessageBox.warning(padre, tr("Terminado con incidencias"),
                            tr(t"{verbo}: {len(r.correctas)}. Con problemas: {len(r.errores)}.\n\n{lista}{resto}"))


def mostrar_en_explorador(ruta: Path) -> None:
    subprocess.Popen(f'explorer /select,"{ruta}"')


def abrir_documento(padre, ruta: Path) -> None:
    if not ruta.is_file():
        avisar_error(padre, ErrorGestor(tr(t"No se encuentra {ruta}. Usa «Comprobar integridad» en Recuperación.")))
    elif ruta.suffix.lower() in EJECUTABLES:
        informar(padre, tr("Es un programa o acceso directo: por seguridad no se ejecuta desde aquí. "
                        "Se mostrará en el Explorador."))
        mostrar_en_explorador(ruta)
    else:
        try:
            os.startfile(ruta)
        except OSError as e:
            avisar_error(padre, e)


def mostrar_comparacion(padre, contenido: str, documentos: list[tuple[str, Path]]) -> None:
    dialogo = QDialog(padre)
    dialogo.setWindowTitle(tr("Comparar"))
    dialogo.resize(760, 460)
    caja = QVBoxLayout(dialogo)
    caja.addWidget(QPlainTextEdit(mensaje(contenido), readOnly=True))
    for nombre, ruta in documentos:
        caja.addLayout(fila(boton(tr("Abrir"), lambda r=ruta: abrir_documento(dialogo, r)), texto(nombre), None))
    caja.addLayout(fila(None, boton(tr("Cerrar"), dialogo.accept, True)))
    dialogo.exec()


def confirmar_movimiento(padre, cuantos: int, origen: str, destino: str) -> bool:
    return confirmar(padre, tr(t"Se van a MOVER {cuantos} archivo(s).\n\nDejarán de estar en:\n{origen}\n\n"
                            t"y pasarán a:\n{destino}\n\n¿Continuar?"), tr("Los archivos saldrán de su carpeta actual"))


def ejecutar(tarea: Tarea) -> None:
    QThreadPool.globalInstance().start(tarea)
