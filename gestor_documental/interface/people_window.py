from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QInputDialog, QSplitter, QVBoxLayout, QWidget

from ..i18n import tr
from .common import Pagina, Tabla, abrir_documento, avisar_error, boton, confirmar, dia, fila, texto
from .preview import con_vista


class PaginaPersonas(Pagina):
    def __init__(self, ventana):
        super().__init__(ventana, tr("Personas"),
                         tr("Las personas nuevas aparecen como propuestas al aprobar documentos. Dos personas pueden "
                         "llamarse igual: tú decides si se unen."))
        self.personas: dict[int, dict] = {}
        self.tabla = Tabla([tr("Nombre"), tr("Estado"), tr("Documentos"), tr("Alias"), tr("Familia"), tr("Posible duplicada de")])
        self.tabla.itemSelectionChanged.connect(self._documentos)
        self.docs = Tabla([tr("Documento"), tr("Papel"), tr("Tipo"), tr("Organismo"), tr("Fecha"), tr("Carpeta")])
        self.docs.ordenable()
        self.docs.doubleClicked.connect(lambda: self._abrir())
        self.titulo = texto(tr("Selecciona una persona para ver su cronología."), "subtitulo")
        inferior = QWidget()
        caja = QVBoxLayout(inferior)
        caja.setContentsMargins(0, 0, 0, 0)
        caja.addWidget(self.titulo)
        lado, casilla, self.panel = con_vista(self.docs, ventana, self._para_ver)
        caja.addWidget(lado, 1)
        caja.addLayout(fila(boton(tr("Abrir"), self._abrir), casilla, None, boton(tr("Cambiar titular / relacionada"), self._rol),
                            boton(tr("Separar a otra persona…"), self._separar)))
        divisor = QSplitter(Qt.Orientation.Vertical)
        divisor.addWidget(self.tabla)
        divisor.addWidget(inferior)
        self.caja.addWidget(divisor)
        self.caja.addLayout(fila(
            boton(tr("Nueva…"), self._nueva), None, boton(tr("Añadir alias…"), self._alias), boton(tr("Familiar…"), self._familiar),
            boton(tr("Unir con…"), self._unir), boton(tr("Renombrar…"), self._renombrar), boton(tr("Confirmar"), self._confirmar, True)))

    def refrescar(self) -> None:
        elegidos = self.tabla.elegidos()[:1]
        self.personas = {p["id"]: p for p in self.srv.personas.listar()}
        self.tabla.llenar([(p["id"], [p["nombre"], tr(p["estado"].capitalize()), str(p["documentos"]), ", ".join(p["alias"]),
                                      "; ".join(p["familia"]), p["similar"]]) for p in self.personas.values()])
        for i, persona_id in enumerate(self.personas):
            if persona_id in elegidos:
                self.tabla.selectRow(i)
        self._documentos()

    def _para_ver(self) -> list:
        ids = self.docs.elegidos()
        if len(ids) != 1:
            return []
        ruta = Path(self.srv.biblioteca.fisica(self.srv.organizador.documento(ids[0]).ruta))
        return [(ruta.name, ruta)]

    def _elegida(self) -> int | None:
        ids = self.tabla.elegidos()
        return ids[0] if len(ids) == 1 else None

    def _documentos(self) -> None:
        persona_id = self._elegida()
        filas = []
        if persona_id is not None:
            for d, rol in self.srv.personas.documentos(persona_id):
                ruta = Path(self.srv.biblioteca.fisica(d.ruta))
                filas.append((d.id, [ruta.name, tr(rol.capitalize()), d.tipo_documental or "", d.organismo or "",
                                     dia(d.fecha_documento),
                                     ruta.parent.relative_to(self.srv.biblioteca.raiz).as_posix()]))
        self.titulo.setText(tr(t"Cronología de {self.personas[persona_id]['nombre']}") if persona_id is not None
                            else tr("Selecciona una persona para ver su cronología."))
        self.docs.llenar(filas)

    def _hacer(self, accion) -> None:
        try:
            accion()
        except Exception as e:
            avisar_error(self, e)
        self.refrescar()

    def _con_texto(self, titulo: str, rotulo: str, accion, inicial: str = "") -> None:
        valor, ok = QInputDialog.getText(self, titulo, rotulo, text=inicial)
        if ok:
            self._hacer(lambda: accion(valor))

    def _elegir_otra(self, persona_id: int, titulo: str, rotulo: str) -> int | None:
        # El número distingue a quienes se llaman igual.
        otras = {tr(t"{p['nombre']} (nº {i}, {p['documentos']} doc.)"): i for i, p in self.personas.items() if i != persona_id}
        if not otras:
            return None
        nombre, ok = QInputDialog.getItem(self, titulo, rotulo, list(otras), 0, False)
        return otras[nombre] if ok else None

    def _nueva(self) -> None:
        self._con_texto(tr("Nueva persona"), tr("Nombre completo:"), self.srv.personas.crear)

    def _confirmar(self) -> None:
        for i in self.tabla.elegidos():
            self._hacer(lambda: self.srv.personas.confirmar(i))

    def _renombrar(self) -> None:
        if (i := self._elegida()) is not None:
            self._con_texto(tr("Renombrar"), tr("Nombre completo:"), lambda v: self.srv.personas.renombrar(i, v),
                            self.personas[i]["nombre"])

    def _alias(self) -> None:
        if (i := self._elegida()) is not None:
            self._con_texto(tr("Añadir alias"), tr("Otra forma en que aparece su nombre:"),
                            lambda v: self.srv.personas.anadir_alias(i, v))

    def _unir(self) -> None:
        if (i := self._elegida()) is None:
            return
        otra = self._elegir_otra(i, tr("Unir personas"), tr(t"«{self.personas[i]['nombre']}» es la misma persona que:"))
        if otra is not None and confirmar(self, tr(t"Los documentos y alias de «{self.personas[i]['nombre']}» pasarán a "
                                                t"«{self.personas[otra]['nombre']}». ¿Son la misma persona?")):
            self._hacer(lambda: self.srv.personas.unir(i, otra))

    def _familiar(self) -> None:
        if (i := self._elegida()) is None:
            return
        nombre = self.personas[i]["nombre"]
        otra = self._elegir_otra(i, tr("Relación familiar"), tr(t"«{nombre}» es familiar de:"))
        if otra is not None:
            self._con_texto(tr("Relación familiar"), tr(t"«{nombre}» es … de «{self.personas[otra]['nombre']}» (madre, hijo…):"),
                            lambda v: self.srv.personas.relacionar(i, otra, v))

    def _separar(self) -> None:
        i, docs = self._elegida(), self.docs.elegidos()
        if i is None or not docs:
            self.titulo.setText(tr("Selecciona los documentos que pertenecen a otra persona."))
            return
        self._con_texto(tr("Separar"), tr(t"Los {len(docs)} documentos elegidos pasarán a una persona nueva. Nombre:"),
                        lambda v: self.srv.personas.separar(i, docs, v), self.personas[i]["nombre"])

    def _rol(self) -> None:
        if (i := self._elegida()) is not None:
            for doc in self.docs.elegidos():
                self._hacer(lambda: self.srv.personas.cambiar_rol(i, doc))

    def _abrir(self) -> None:
        for doc in self.docs.elegidos()[:1]:
            try:
                abrir_documento(self, self.srv.biblioteca.fisica(self.srv.organizador.documento(doc).ruta))
            except Exception as e:
                avisar_error(self, e)
