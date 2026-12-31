"""Panel de configuración de la inteligencia artificial."""
from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QLineEdit, QPlainTextEdit, QSpinBox,
                               QVBoxLayout, QWidget)

from ..ai.ai_manager import PROVEEDORES, crear_proveedor
from ..errors import ErrorGestor
from ..i18n import mensaje, tr
from ..security.credentials_manager import borrar_clave, guardar_clave, leer_clave
from .common import Tabla, avisar_error, boton, confirmar, fecha, fila, informar, texto


class PanelIA(QWidget):
    def __init__(self, ventana):
        super().__init__()
        self.ventana, self.srv = ventana, ventana.srv
        caja = QVBoxLayout(self)
        self.activa = QCheckBox(tr("Permitir el análisis con IA en la nube"))
        self.proveedor = QComboBox()
        for clave, ficha in PROVEEDORES.items():
            self.proveedor.addItem(ficha.nombre, clave)
        self.modelo = QComboBox(editable=True)
        self.clave = QLineEdit(echoMode=QLineEdit.EchoMode.Password)
        self.entrada, self.salida = (QDoubleSpinBox(maximum=1000, decimals=3, singleStep=0.1, suffix=" $") for _ in "12")
        self.presupuesto = QDoubleSpinBox(maximum=10000, decimals=2, suffix=" $")
        self.diario = QSpinBox(minimum=1, maximum=10000)
        self.simultaneas = QSpinBox(minimum=1, maximum=8)
        self.caracteres = QSpinBox(minimum=1000, maximum=200000, singleStep=1000)
        self.exclusiones = QPlainTextEdit(maximumHeight=70)
        self.exclusiones.setPlaceholderText(tr("Un término por línea, por ejemplo:\nconfidencial\ntestamento"))
        self.privacidad, self.consumo = texto("", "aviso"), texto("")
        formulario = QFormLayout()
        for rotulo, w in (
                ("", self.activa), (tr("Proveedor"), self.proveedor),
                (tr("Modelo"), self._junto(self.modelo, boton(tr("Ver disponibles"), self._modelos))),
                (tr("Clave API"), self._junto(self.clave, boton(tr("Borrar clave"), self._borrar))),
                (tr("Precio por millón de tokens"), self._junto(texto(tr("entrada")), self.entrada, texto(tr("salida")), self.salida, None)),
                (tr("Presupuesto mensual"), self._junto(self.presupuesto, texto(tr("consultas al día")), self.diario,
                                                    texto(tr("a la vez")), self.simultaneas, None)),
                (tr("Máximo de caracteres por documento"), self._junto(self.caracteres, None)),
                (tr("No enviar si el nombre, la\ncarpeta o el texto contienen"), self.exclusiones)):
            formulario.addRow(rotulo, w)
        caja.addLayout(formulario)
        caja.addWidget(self.privacidad)
        caja.addLayout(fila(self.consumo, None, boton(tr("Guardar"), self._guardar, True)))
        self.registro = Tabla([tr("Consulta"), tr("Proveedor"), tr("Modelo"), tr("Caracteres"), tr("Tokens"), tr("Coste"), tr("Estado")], 6)
        self.registro.setMinimumHeight(110)
        caja.addWidget(self.registro)
        self.proveedor.currentIndexChanged.connect(lambda: self._cambio_proveedor())
        self.modelo.currentTextChanged.connect(self._cambio_modelo)

    @staticmethod
    def _junto(*elementos) -> QWidget:
        w = QWidget()
        caja = fila(*elementos)
        caja.setContentsMargins(0, 0, 0, 0)
        w.setLayout(caja)
        return w

    def refrescar(self) -> None:
        c = self.srv.config
        self.activa.setChecked(c.ia_activa)
        self.proveedor.setCurrentIndex(max(0, self.proveedor.findData(c.ia_proveedor)))
        self._cambio_proveedor()
        self.modelo.setCurrentText(c.ia_modelo)
        for w, valor in ((self.entrada, c.ia_precio_entrada), (self.salida, c.ia_precio_salida),
                         (self.presupuesto, c.ia_presupuesto_mensual), (self.diario, c.ia_max_diario),
                         (self.simultaneas, c.ia_simultaneas), (self.caracteres, c.ia_max_caracteres)):
            w.setValue(valor)
        self.exclusiones.setPlainText(c.ia_exclusiones)
        consumo = self.srv.ia.consumo()
        self.consumo.setText(tr(t"Este mes: {consumo['mes']:.4f} $ · Hoy: {consumo['hoy']} consultas"))
        self.registro.llenar([(q.id, [fecha(q.creada), q.proveedor, q.modelo, str(q.caracteres),
                                      f"{q.tokens_entrada or 0} + {q.tokens_salida or 0}", f"{q.coste:.5f} $",
                                      mensaje(q.error) if q.error else tr(q.estado.replace("_", " ").capitalize())])
                              for q in self.srv.ia.consultas()])

    def _cambio_proveedor(self) -> None:
        clave = self.proveedor.currentData()
        ficha = PROVEEDORES[clave]
        self.modelo.clear()
        self.modelo.addItems(list(ficha.modelos))
        self.modelo.setCurrentIndex(0)
        self.privacidad.setText(
            tr(t"Se envía a {ficha.nombre}: el nombre del archivo, el texto extraído, los nombres de tus carpetas (que "
            t"pueden incluir nombres de personas) y tus últimas correcciones. No se envían los archivos ni las rutas del equipo.\n{mensaje(ficha.privacidad)}"))
        self.clave.clear()
        try:
            guardada = bool(leer_clave(clave))
        except ErrorGestor as e:
            self.clave.setPlaceholderText(mensaje(e))
        else:
            self.clave.setPlaceholderText(tr("Guardada en Windows (escribe otra para cambiarla)") if guardada
                                          else tr("Pega aquí la clave API"))

    def _cambio_modelo(self, modelo: str) -> None:
        precios = PROVEEDORES[self.proveedor.currentData()].modelos.get(modelo)
        if precios:
            self.entrada.setValue(precios[0])
            self.salida.setValue(precios[1])

    def _modelos(self) -> None:
        proveedor, escrita = self.proveedor.currentData(), self.clave.text().strip()

        def tarea(_):
            clave = escrita or leer_clave(proveedor)
            if not clave:
                raise ErrorGestor(tr("Escribe antes la clave API."))
            return crear_proveedor(proveedor, clave, "").modelos()

        def fin(modelos):
            actual = self.modelo.currentText()
            nuevos = [m for m in modelos if self.modelo.findText(m) < 0]
            self.modelo.addItems(nuevos)
            self.modelo.setCurrentText(actual)
            informar(self, tr(t"Conexión correcta: {len(modelos)} modelos disponibles. Si eliges uno sin precio conocido, "
                           t"escribe tú su precio para que funcione el presupuesto."))
        self.ventana.en_segundo_plano(tarea, fin)

    def _borrar(self) -> None:
        if confirmar(self, tr("¿Borrar de Windows la clave de este proveedor?")):
            try:
                borrar_clave(self.proveedor.currentData())
            except ErrorGestor as e:
                avisar_error(self, e)
            self._cambio_proveedor()

    def _guardar(self) -> None:
        c, proveedor = self.srv.config, self.proveedor.currentData()
        modelo = self.modelo.currentText().strip()
        nombre = PROVEEDORES[proveedor].nombre
        try:
            if self.activa.isChecked():
                if not modelo or not (self.entrada.value() and self.salida.value()):
                    raise ErrorGestor(tr("Indica el modelo y sus precios: sin ellos no se puede controlar el gasto."))
                if (not c.ia_activa or c.ia_proveedor != proveedor) and not confirmar(
                        self, tr(t"Al analizar, el texto de tus documentos saldrá de este ordenador hacia {nombre}.\n\n"
                              t"{mensaje(PROVEEDORES[proveedor].privacidad)}\n\nSolo se enviarán los que analices tú. ¿Activarlo?"),
                        tr("Envío de documentos a la nube")):
                    return
            if self.clave.text().strip():
                guardar_clave(proveedor, self.clave.text())
            c.ia_activa, c.ia_proveedor, c.ia_modelo = self.activa.isChecked(), proveedor, modelo
            c.ia_precio_entrada, c.ia_precio_salida = self.entrada.value(), self.salida.value()
            c.ia_presupuesto_mensual, c.ia_max_diario = self.presupuesto.value(), self.diario.value()
            c.ia_simultaneas, c.ia_max_caracteres = self.simultaneas.value(), self.caracteres.value()
            c.ia_exclusiones = self.exclusiones.toPlainText().strip()
            c.guardar()
            informar(self, tr("Configuración de IA guardada."))
        except (ErrorGestor, OSError) as e:
            avisar_error(self, e)
            return
        self.refrescar()
