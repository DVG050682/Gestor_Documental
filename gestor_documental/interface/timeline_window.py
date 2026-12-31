"""Cronología global, por persona y por cualquier otro dato."""
from __future__ import annotations

from datetime import date

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QCheckBox, QComboBox, QGridLayout, QLineEdit, QTreeWidget, QTreeWidgetItem

from ..i18n import tr
from ..timeline.timeline_manager import Filtro
from .columns import Columnas
from .common import Pagina, abrir_documento, avisar_error, boton, cuantos, dia, fila, mostrar_en_explorador, texto
from .inbox_window import texto_a_fecha
from .preview import con_vista
from .relations_window import DialogoRelacionados

DATO = Qt.ItemDataRole.UserRole
MAXIMO = 2000


class PaginaCronologia(Pagina):
    def __init__(self, ventana):
        super().__init__(ventana, tr("Cronología"),
                         tr("Tus documentos por la fecha que figura en ellos, no por la del archivo. Los que no tienen fecha van aparte."))
        self._espera = QTimer(self, singleShot=True, interval=250)
        self._espera.timeout.connect(self._listar)
        self.persona, self.categoria = QComboBox(), QComboBox()
        self.tipo, self.organismo = QComboBox(editable=True), QComboBox(editable=True)
        self.asunto = QLineEdit(placeholderText=tr("Palabras del asunto, el nombre o el resumen"))
        self.desde, self.hasta = QLineEdit(placeholderText=tr("DD/MM/AAAA o un año")), QLineEdit(placeholderText=tr("DD/MM/AAAA o un año"))
        rejilla = QGridLayout()
        for i, (rotulo, campo) in enumerate(((tr("Persona"), self.persona), (tr("Categoría"), self.categoria), (tr("Tipo"), self.tipo),
                                             (tr("Organismo"), self.organismo), (tr("Asunto"), self.asunto), (tr("Desde"), self.desde),
                                             (tr("Hasta"), self.hasta))):
            fila_, columna = divmod(i, 4)
            rejilla.addWidget(texto(rotulo), fila_, columna * 2)
            rejilla.addWidget(campo, fila_, columna * 2 + 1)
            rejilla.setColumnStretch(columna * 2 + 1, 1)
            if isinstance(campo, QComboBox):
                campo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
                campo.setMinimumContentsLength(10)
                campo.currentTextChanged.connect(lambda *_: self._espera.start())
            else:
                campo.textChanged.connect(lambda *_: self._espera.start())
        rejilla.addWidget(boton(tr("Quitar filtros"), self._limpiar), 1, 7)
        self.caja.addLayout(rejilla)
        self.arbol = QTreeWidget()
        self.arbol.setHeaderLabels([tr("Fecha"), tr("Documento"), tr("Tipo"), tr("Organismo"), tr("Personas"), tr("Incorporado")])
        self.arbol.setAlternatingRowColors(True)
        self.arbol.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.columnas = Columnas(self.arbol, 1)
        self.arbol.itemDoubleClicked.connect(lambda *_: self._abrir())
        divisor, casilla, self.panel = con_vista(self.arbol, ventana, self._para_ver)
        self.caja.addWidget(divisor, 1)
        self.antiguos = QCheckBox(tr("Empezar por los más antiguos"))
        self.antiguos.toggled.connect(lambda: self._listar())
        self.estado = texto("")
        pie = fila(self.estado, self.antiguos, casilla)
        pie.setStretch(0, 1)
        self.caja.addLayout(pie)
        self.caja.addLayout(fila(boton(tr("Abrir"), self._abrir, True), boton(tr("Mostrar en el Explorador"), self._ubicar),
                                 boton(tr("Relacionados…"), self._relacionados), None))

    def refrescar(self) -> None:
        opciones = self.srv.cronologia.opciones()
        for campo, vacio, valores in ((self.persona, tr("Todas"), opciones["personas"]),
                                      (self.categoria, tr("Todas"), [(c, c) for c in opciones["categorias"]]),
                                      (self.tipo, "", [(t, t) for t in opciones["tipos"]]),
                                      (self.organismo, "", [(o, o) for o in opciones["organismos"]])):
            actual, escrito = campo.currentData(), campo.currentText()
            campo.blockSignals(True)
            campo.clear()
            campo.addItem(vacio, None)
            for rotulo, dato in valores:
                campo.addItem(rotulo, dato)
            if campo.isEditable():
                campo.setCurrentText(escrito)
                campo.lineEdit().setPlaceholderText(tr("Cualquiera"))
            else:
                campo.setCurrentIndex(max(0, campo.findData(actual)))
            campo.blockSignals(False)
        self._listar()

    def _limpiar(self) -> None:
        for campo in (self.persona, self.categoria):
            campo.setCurrentIndex(0)
        for campo in (self.tipo, self.organismo):
            campo.setCurrentText("")
        for campo in (self.asunto, self.desde, self.hasta):
            campo.clear()
        self._listar()

    @staticmethod
    def _fecha(contenido: str, final: bool) -> date | None:
        """Fecha o solo el año; None si está vacío o a medio escribir."""
        contenido = contenido.strip()
        if len(contenido) == 4 and contenido.isdigit() and int(contenido) > 0:
            return date(int(contenido), 12, 31) if final else date(int(contenido), 1, 1)
        try:
            return date.fromisoformat(texto_a_fecha(contenido) or "")
        except ValueError:
            return None

    def _listar(self) -> None:
        filtro = Filtro(self.persona.currentData(), self.categoria.currentData() or "", self.tipo.currentText().strip(),
                        self.organismo.currentText().strip(), self.asunto.text().strip(), self._fecha(self.desde.text(), False),
                        self._fecha(self.hasta.text(), True))
        anios, sin_fecha = self.srv.cronologia.consultar(filtro, not self.antiguos.isChecked())
        self.arbol.clear()
        quedan = MAXIMO
        for rotulo, lista in [(str(a), l) for a, l in anios] + ([(tr("Sin fecha en el documento"), sin_fecha)] if sin_fecha else []):
            if quedan <= 0:
                break
            cabeza = QTreeWidgetItem([f"{rotulo}  ({len(lista)})"])
            letra = cabeza.font(0)
            letra.setBold(True)
            cabeza.setFont(0, letra)
            self.arbol.addTopLevelItem(cabeza)
            cabeza.setFirstColumnSpanned(True)
            for f in lista[:quedan]:
                d = f.doc
                hija = QTreeWidgetItem([str(dia(d.fecha_documento)) or "—", f.nombre, d.tipo_documental or "", d.organismo or "",
                                        f.nombres, str(dia(d.incorporado))])
                hija.setData(0, DATO, f)
                for columna, contenido in ((1, f"{f.carpeta}/{f.nombre}\n{d.asunto or ''}"), (2, d.tipo_documental or ""),
                                           (3, d.organismo or ""), (4, f.nombres)):
                    hija.setToolTip(columna, contenido)
                cabeza.addChild(hija)
            quedan -= len(lista)
            cabeza.setExpanded(True)
        self.columnas.contenido()
        total = sum(len(l) for _, l in anios)
        partes = [cuantos(total, tr("documento"), tr("documentos")) + tr(" con fecha")]
        if sin_fecha:
            partes.append(tr(t"{len(sin_fecha)} sin ella (puedes ponérsela con «Editar datos…» en el Explorador documental)"))
        elif filtro.desde or filtro.hasta:
            partes.append(tr("con un periodo elegido no salen los que no tienen fecha"))
        for campo, final, rotulo in ((self.desde, False, tr("Desde")), (self.hasta, True, tr("Hasta"))):
            if campo.text().strip() and not self._fecha(campo.text(), final):
                partes.append(tr(t"«{rotulo}» no es una fecha válida y no se aplica"))
        if total + len(sin_fecha) > MAXIMO:
            partes.append(tr(t"se muestran los {MAXIMO} primeros"))
        self.estado.setText(" · ".join(partes))

    def _para_ver(self) -> list:
        fichas = [f for i in self.arbol.selectedItems() if (f := i.data(0, DATO))]
        return [(f.nombre, Path(self.srv.biblioteca.fisica(f.doc.ruta))) for f in fichas]

    def _elegida(self):
        f = next((i.data(0, DATO) for i in self.arbol.selectedItems()), None)
        if f is None:
            self.estado.setText(tr("Selecciona antes un documento."))
        return f

    def _abrir(self) -> None:
        if (f := self._elegida()):
            try:
                abrir_documento(self, self.srv.biblioteca.fisica(self.srv.organizador.documento(f.id).ruta))
            except Exception as e:
                avisar_error(self, e)

    def _ubicar(self) -> None:
        if (f := self._elegida()):
            mostrar_en_explorador(self.srv.biblioteca.fisica(f.doc.ruta))

    def _relacionados(self) -> None:
        if (f := self._elegida()):
            DialogoRelacionados(self, self.srv, f).exec()
