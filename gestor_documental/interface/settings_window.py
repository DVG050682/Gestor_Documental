from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QLineEdit, QSpinBox, QCheckBox,
                               QScrollArea, QTabWidget, QVBoxLayout, QWidget)

from .. import __version__, updates
from ..alerts.alert_manager import leer_antelacion
from ..alerts.notification_manager import al_iniciar_windows, fijar_al_iniciar
from ..i18n import IDIOMAS, idioma, poner_idioma, tr
from ..organization.migration import migrar_biblioteca
from .ai_settings import PanelIA
from .common import Pagina, avisar_error, boton, confirmar, fila, informar, texto


ROTULO_IDIOMA = "Idioma · Language · 语言"


def elegir_carpeta(padre, titulo: str, inicial: str = "") -> str:
    return QFileDialog.getExistingDirectory(padre, titulo, inicial)


def lista_idiomas() -> QComboBox:
    """Cada idioma con su propio nombre, para encontrarlo aunque no se entienda el actual."""
    lista = QComboBox()
    lista.setObjectName("idiomas")
    for codigo, nombre in IDIOMAS.items():
        lista.addItem(nombre, codigo)
    lista.setCurrentIndex(lista.findData(idioma()))
    return lista


class DialogoInicial(QDialog):
    """Primera ejecución: elegir el idioma y las dos carpetas."""
    OTRO_IDIOMA = 2

    def __init__(self, srv):
        super().__init__()
        self.srv = srv
        self.idioma = lista_idiomas()
        self.idioma.activated.connect(self._cambiar_idioma)
        self.setWindowTitle(tr("Configuración inicial"))
        self.setMinimumWidth(620)
        caja = QVBoxLayout(self)
        caja.addWidget(texto(tr("Bienvenido al gestor documental"), "subtitulo"))
        caja.addWidget(texto(
            tr("Elige la carpeta donde dejas los documentos por organizar y la carpeta que será tu biblioteca "
            "definitiva. En la biblioteca se crearán las carpetas temáticas iniciales (01_PERSONAL, 02_FAMILIA…). "
            "Ahora no se moverá ningún documento.")))
        formulario, self.origen, self.destino = QFormLayout(), QLineEdit(), QLineEdit()
        formulario.addRow(ROTULO_IDIOMA, self.idioma)
        for rotulo, campo in ((tr("Carpeta de origen"), self.origen), (tr("Biblioteca"), self.destino)):
            contenedor = QWidget()
            contenedor.setLayout(fila(campo, boton(tr("Elegir…"), lambda c=campo, r=rotulo: self._elegir(c, r))))
            formulario.addRow(rotulo, contenedor)
        caja.addLayout(formulario)
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botones.button(QDialogButtonBox.StandardButton.Ok).setText(tr("Empezar"))
        botones.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("Salir"))
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        caja.addWidget(botones)

    def _cambiar_idioma(self) -> None:
        if self.idioma.currentData() != idioma():
            self.srv.config.idioma = poner_idioma(self.idioma.currentData())  # se guarda al terminar
            self.done(self.OTRO_IDIOMA)

    def _elegir(self, campo: QLineEdit, titulo: str) -> None:
        carpeta = elegir_carpeta(self, titulo, campo.text())
        if carpeta:
            campo.setText(str(Path(carpeta)))

    def accept(self) -> None:
        rutas = [Path(c.text().strip()) for c in (self.origen, self.destino)]
        if not all(r.is_absolute() for r in rutas):
            return informar(self, tr("Elige las dos carpetas."))
        try:
            self.srv.configurar(*rutas)
        except Exception as e:
            return avisar_error(self, e)
        super().accept()


class PaginaConfiguracion(Pagina):
    def __init__(self, ventana):
        super().__init__(ventana, tr("Configuración"))
        self.origen, self.destino, self.copias = QLineEdit(), QLineEdit(), QLineEdit()
        for campo in (self.origen, self.destino, self.copias):
            campo.setReadOnly(True)
        self.conservar, self.dias = QSpinBox(minimum=1, maximum=500), QSpinBox(minimum=1, maximum=90)
        self.nombre = QLineEdit(placeholderText=tr("Nombre y apellidos"))
        self.nombre.setToolTip(tr("Tus documentos personales irán a 01_PERSONAL y los de los demás, a 02_FAMILIA"))
        self.idioma = lista_idiomas()
        self.idioma.activated.connect(self._cambiar_idioma)
        formulario = QFormLayout()
        formulario.addRow(ROTULO_IDIOMA, self.idioma)
        for rotulo, elementos in (
                (tr("Carpeta de origen"), (self.origen, boton(tr("Cambiar…"), self._origen))),
                (tr("Biblioteca"), (self.destino, boton(tr("Migrar…"), self._migrar))),
                (tr("Segunda ubicación de copias"), (self.copias, boton(tr("Elegir…"), self._copias),
                                                 boton(tr("Quitar"), lambda: self._fijar_copias("")))),
                (tr("Copias automáticas que se conservan"), (self.conservar, None)),
                (tr("Días entre copias automáticas"), (self.dias, None))):
            contenedor = QWidget()
            contenedor.setLayout(fila(*elementos))
            formulario.addRow(rotulo, contenedor)
        formulario.addRow(tr("Tu nombre completo"), self.nombre)
        formulario.addRow("", texto(tr("Separa tus documentos de los de tu familia. No se envía a la IA.")))
        self.vigilar = QCheckBox(tr("Detectar automáticamente los archivos nuevos de la carpeta de origen"))
        formulario.addRow("", self.vigilar)
        general = QWidget()
        caja = QVBoxLayout(general)
        caja.addLayout(formulario)
        caja.addLayout(fila(None, boton(tr("Guardar"), self._guardar, True)))
        caja.addWidget(texto(tr(t"Datos internos del programa: {self.srv.datos}")))
        caja.addLayout(fila(texto(tr(t"Versión {__version__}")), boton(tr("Buscar actualizaciones"), self._actualizaciones), None))
        caja.addStretch()
        self.antelacion = QLineEdit(placeholderText="60, 30, 7, 0")
        self.notificar = QCheckBox(tr("Mostrar notificaciones de Windows mientras el programa está abierto"))
        self.al_iniciar = QCheckBox(tr("Avisar también al iniciar Windows, sin abrir el programa"))
        avisos, formulario = QWidget(), QFormLayout()
        formulario.addRow(tr("Avisar con (días)"), self.antelacion)
        formulario.addRow("", texto(tr("Días antes de cada vencimiento, separados por comas. 0 es el mismo día.")))
        formulario.addRow("", self.notificar)
        formulario.addRow("", self.al_iniciar)
        formulario.addRow("", texto(tr("Al entrar en Windows se consultan tus vencimientos, se enseña el aviso si toca y se cierra. No se queda "
                                    "en marcha. Añade una entrada al inicio de tu usuario de Windows, que se quita al desmarcarla.")))
        caja = QVBoxLayout(avisos)
        caja.addLayout(formulario)
        caja.addLayout(fila(None, boton(tr("Guardar"), self._guardar_avisos, True)))
        caja.addStretch()
        self.ia = PanelIA(ventana)
        desplazable = QScrollArea(widgetResizable=True)
        desplazable.setWidget(self.ia)
        self.pestanas = QTabWidget()
        self.pestanas.addTab(general, tr("Carpetas y copias"))
        self.pestanas.addTab(desplazable, tr("Inteligencia artificial"))
        self.pestanas.addTab(avisos, tr("Avisos"))
        self.caja.addWidget(self.pestanas)

    def refrescar(self) -> None:
        c = self.srv.config
        self.origen.setText(c.carpeta_origen)
        self.destino.setText(c.carpeta_destino)
        self.copias.setText(c.carpeta_copias or tr("(ninguna)"))
        self.conservar.setValue(c.copias_automaticas_a_conservar)
        self.dias.setValue(c.dias_entre_copias)
        self.vigilar.setChecked(c.vigilar_origen)
        self.nombre.setText(c.nombre_titular)
        self.antelacion.setText(", ".join(map(str, c.avisos_antelacion)))
        self.notificar.setChecked(c.notificaciones)
        self.al_iniciar.setChecked(al_iniciar_windows())
        self.ia.refrescar()

    def _intentar(self, accion) -> None:
        try:
            accion()
        except Exception as e:
            avisar_error(self, e)
        self.refrescar()

    def _cambiar_idioma(self) -> None:
        """Se aplica al momento: la ventana se cierra y se vuelve a abrir en el nuevo idioma."""
        nuevo, anterior = self.idioma.currentData(), self.srv.config.idioma
        if nuevo == idioma():
            return
        self.srv.config.idioma = nuevo
        try:
            self.srv.config.guardar()
        except OSError as e:
            self.srv.config.idioma = anterior
            self.idioma.setCurrentIndex(self.idioma.findData(idioma()))
            return avisar_error(self, e)
        self.ventana.cambiar_idioma()

    def _actualizaciones(self) -> None:
        def fin(nueva):
            if not nueva:
                return informar(self, tr("No hay ninguna versión más reciente."))
            if confirmar(self, tr(t"Hay una versión nueva: {nueva}. Tienes la {__version__}.\n\nSe abrirá la página de descarga. Descarga el "
                                  t"instalador, cierra el programa y ábrelo: tus documentos y tu configuración se conservan.\n\n"
                                  t"¿Abrir la página?"), tr("Buscar actualizaciones")):
                QDesktopServices.openUrl(QUrl(updates.DESCARGA))
        self.ventana.en_segundo_plano(lambda t: updates.buscar(), fin)

    def _origen(self) -> None:
        carpeta = elegir_carpeta(self, tr("Carpeta de origen"), self.origen.text())
        if carpeta:
            self._intentar(lambda: self.srv.cambiar_origen(Path(carpeta)))
            self.ventana.vigilar()

    def _copias(self) -> None:
        carpeta = elegir_carpeta(self, tr("Segunda ubicación de copias"))
        if carpeta:
            self._fijar_copias(str(Path(carpeta)))

    def _fijar_copias(self, carpeta: str) -> None:
        self.srv.config.carpeta_copias = carpeta
        self._intentar(self.srv.config.guardar)

    def _guardar(self) -> None:
        self.srv.config.copias_automaticas_a_conservar = self.conservar.value()
        self.srv.config.dias_entre_copias = self.dias.value()
        self.srv.config.vigilar_origen = self.vigilar.isChecked()
        self.srv.config.nombre_titular = " ".join(self.nombre.text().split())
        self._intentar(self.srv.config.guardar)
        self.ventana.vigilar()

    def _guardar_avisos(self) -> None:
        def accion():
            self.srv.config.avisos_antelacion = leer_antelacion(self.antelacion.text())
            self.srv.config.notificaciones = self.notificar.isChecked()
            self.srv.config.guardar()
            if self.al_iniciar.isChecked() != al_iniciar_windows():
                fijar_al_iniciar(self.al_iniciar.isChecked())
        self._intentar(accion)

    def _migrar(self) -> None:
        if not confirmar(self, tr("ATENCIÓN: vas a cambiar la ubicación de toda tu biblioteca.\n\n"
                               "Afecta a referencias, índice, historial y organización. Se hará así:\n"
                               "  1. Comprobar el espacio disponible.\n  2. Copia de seguridad del índice.\n"
                               "  3. Copiar y verificar todos los archivos.\n  4. Cambiar a la nueva carpeta.\n\n"
                               "La carpeta actual NO se borra y puedes cancelar mientras se copia. ¿Continuar?"),
                         tr("Cambio de biblioteca")):
            return
        carpeta = elegir_carpeta(self, tr("Nueva carpeta (debe estar vacía)"))
        if not carpeta or not confirmar(self, tr(t"La biblioteca pasará a:\n{Path(carpeta)}\n\n¿Empezar la migración?")):
            return
        antigua = self.srv.config.carpeta_destino

        def fin(n):
            self.refrescar()
            informar(self, tr(t"{n} archivos copiados y verificados.\n\nLa carpeta anterior sigue en {antigua}. "
                           t"Bórrala tú cuando estés seguro."))
        self.ventana.en_segundo_plano(
            lambda t: migrar_biblioteca(self.srv, Path(carpeta),
                                        lambda n, total, x: t.progreso(n, tr(t"({n} de {total}) {x}")), t.cancelada),
            fin, cancelable=True)
