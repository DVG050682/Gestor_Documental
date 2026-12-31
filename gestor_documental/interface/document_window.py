from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QInputDialog, QLineEdit, QVBoxLayout

from ..documents.catalog import fichas
from ..i18n import mensaje, tr
from ..organization.library import PREFIJO
from ..security.recovery_manager import Informe
from .inbox_window import fecha_a_texto, personas_a_texto, texto_a_fecha, texto_a_personas
from .alerts_window import DialogoAlerta
from .common import (Pagina, Tabla, abrir_documento, avisar_error, boton, confirmar, confirmar_movimiento, cuantos, dia, fecha, fila,
                     mostrar_en_explorador, resumir, tamano, texto)
from .preview import con_vista
from .relations_window import DialogoRelacionados


COLUMNAS = ["Nombre", "Carpeta", "Tipo", "Organismo", "Fecha doc.", "Tamaño", "Incorporado"]
MAXIMO = 500


class DialogoDatos(QDialog):
    """Corrige los datos de un documento ya aprobado."""

    def __init__(self, padre, nombre: str, datos: dict, guardar):
        super().__init__(padre)
        self.setWindowTitle(tr("Editar datos"))
        self.setMinimumWidth(560)
        self._guardar = guardar
        caja, formulario = QVBoxLayout(self), QFormLayout()
        caja.addWidget(texto(nombre, "subtitulo"))
        caja.addWidget(texto(tr("Cambia los datos, no el archivo. Su nombre y su carpeta se cambian con «Renombrar…» y «Mover a…».")))
        self.campos = {}
        for rotulo, clave, valor in (
                (tr("Tipo"), "tipo_documental", datos["tipo_documental"]), (tr("Asunto"), "asunto", datos["asunto"]),
                (tr("Organismo"), "organismo", datos["organismo"]),
                (tr("Fecha"), "fecha_documento", fecha_a_texto(datos["fecha_documento"])),
                (tr("Personas"), "personas", personas_a_texto(datos["personas"]))):
            self.campos[clave] = QLineEdit(valor)
            formulario.addRow(rotulo, self.campos[clave])
        self.campos["fecha_documento"].setPlaceholderText(tr("DD/MM/AAAA"))
        self.campos["personas"].setPlaceholderText(tr("Ana Ruiz; Luis Gil (relacionada)"))
        caja.addLayout(formulario)
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        botones.button(QDialogButtonBox.StandardButton.Save).setText(tr("Guardar"))
        botones.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("Cancelar"))
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        caja.addWidget(botones)

    def accept(self) -> None:
        datos = {c: w.text().strip() for c, w in self.campos.items()}
        datos["fecha_documento"] = texto_a_fecha(datos["fecha_documento"])
        datos["personas"] = texto_a_personas(datos["personas"])
        try:
            self._guardar(datos)
        except Exception as e:
            return avisar_error(self, e)  # la ventana sigue abierta con lo escrito
        super().accept()


class PaginaDocumentos(Pagina):
    def __init__(self, ventana):
        super().__init__(ventana, tr("Explorador documental"),
                         tr("Los cambios que hagas en el Explorador de Windows se detectan al entrar aquí o con «Actualizar». Para ordenar la "
                         "lista, haz clic en el título de una columna."))
        self.filtro = QLineEdit()
        self.filtro.setPlaceholderText(tr("Filtrar por nombre, carpeta, tipo, organismo o asunto…"))
        self.filtro.setClearButtonEnabled(True)
        self._espera = QTimer(self, singleShot=True, interval=250)
        self._espera.timeout.connect(self._listar)
        self.filtro.textChanged.connect(lambda: self._espera.start())
        self.tabla = Tabla([tr(c) for c in COLUMNAS])
        self.tabla.maximo = MAXIMO
        columna, _, sentido = self.srv.config.orden_documentos.partition("|")
        self.tabla.ordenable(self._ordenada, (COLUMNAS.index(columna) if columna in COLUMNAS else 6, sentido != "asc"))
        self.tabla.doubleClicked.connect(lambda: self._con_ruta(abrir_documento))
        self.estado = texto("")
        self.vinculos = texto("")
        self.vinculos.hide()
        self.tabla.itemSelectionChanged.connect(self._ver_vinculos)
        self.caja.addLayout(fila(self.filtro, boton(tr("Vencimiento…"), self._vencimiento),
                                 boton(tr("Relacionados…"), self._relacionados)))
        divisor, casilla, self.panel = con_vista(self.tabla, ventana, self._para_ver)
        self.caja.addWidget(divisor, 1)
        self.caja.addWidget(self.vinculos)
        pie = fila(self.estado, casilla)
        pie.setStretch(0, 1)
        self.caja.addLayout(pie)
        self.caja.addLayout(fila(
            boton(tr("Actualizar"), self._actualizar), boton(tr("Abrir"), lambda: self._con_ruta(abrir_documento), True),
            boton(tr("Mostrar en el Explorador"), lambda: self._con_ruta(lambda _, r: mostrar_en_explorador(r))),
            None, boton(tr("Editar datos…"), self._editar), boton(tr("Renombrar…"), self._renombrar), boton(tr("Mover a…"), self._mover),
            boton(tr("Enviar a la papelera"), self._papelera)))

    def refrescar(self) -> None:
        self._listar()
        # Al entrar se pone al día en silencio; si la biblioteca no está conectada se avisa sin interrumpir.
        self.ventana.en_segundo_plano(lambda t: self.srv.recuperacion.sincronizar(), self._sincronizado,
                                      silenciosa=True, al_fallar=lambda e: self.estado.setText(mensaje(e)))

    def _sincronizado(self, resultado) -> None:
        informe, cambios = resultado
        self._listar()
        partes = [f"{len(lista)} {rotulo}" for lista, rotulo in (
            (informe.no_registrados, tr("añadidos")), (informe.reubicados, tr("cambiados de sitio")),
            (informe.reaparecidos, tr("recuperados"))) if lista]
        if cambios and informe.faltantes:
            partes.append(tr(t"{len(informe.faltantes)} ya no están en el disco"))
        if informe.modificados:
            partes.append(tr(t"{len(informe.modificados)} editados (pulsa «Actualizar» para revisarlos)"))
        if partes:
            self.estado.setText(tr(t"{self.estado.text()} · Cambios externos: {', '.join(partes)}"))

    def _actualizar(self) -> None:
        def fin(resultado):
            self._sincronizado(resultado)
            informe = resultado[0]
            if not informe.modificados:
                return
            lista = "\n".join(f"• {m[1][len(PREFIJO):]}" for m in informe.modificados[:10])
            if confirmar(self, tr(t"{len(informe.modificados)} documento(s) tienen un contenido distinto del registrado:"
                               t"\n\n{lista}\n\n¿Los has editado tú? Si aceptas, se registrará su versión actual. "
                               t"Si no, revísalos: podrían estar dañados."), tr("Documentos modificados")):
                solo = Informe(modificados=informe.modificados)
                self.ventana.en_segundo_plano(
                    lambda t: self.srv.recuperacion.reconstruir_indice(solo, aceptar_modificados=True),
                    lambda _: self._listar())
        self.ventana.en_segundo_plano(lambda t: self.srv.recuperacion.sincronizar(t.progreso), fin)

    def _ordenada(self) -> None:
        self.tabla._reordenar()
        columna, descendente = self.tabla.orden
        self.srv.config.orden_documentos = f"{COLUMNAS[columna]}|{'desc' if descendente else 'asc'}"
        try:
            self.srv.config.guardar()
        except OSError:
            pass  # solo se perdería el orden para la próxima vez

    def _listar(self) -> None:
        # Se piden todos para ordenar el conjunto completo; la tabla enseña los primeros.
        docs, total = self.srv.organizador.listar(texto=self.filtro.text().strip().replace("\\", "/"), limite=None)
        filas = []
        for d in docs:
            carpeta, _, nombre = d.ruta[len(PREFIJO):].rpartition("/")
            filas.append((d.id, [nombre, carpeta, d.tipo_documental or "", d.organismo or "",
                                 dia(d.fecha_documento), tamano(d.tamano), fecha(d.incorporado)]))
        self.tabla.llenar(filas)
        self.estado.setText(cuantos(total, tr("documento"), tr("documentos")) + (tr(t" (se muestran los {MAXIMO} primeros; usa el filtro)")
                                                     if total > MAXIMO else ""))

    def _para_ver(self) -> list:
        ids = self.tabla.elegidos()
        if len(ids) != 1:
            return []
        ruta = self.srv.biblioteca.fisica(self.srv.organizador.documento(ids[0]).ruta)
        return [(Path(ruta).name, Path(ruta))]

    def _ver_vinculos(self) -> None:
        ids = self.tabla.elegidos()
        self.vinculos.hide()
        if len(ids) == 1:
            def mostrar(frase):
                if frase and self.tabla.elegidos() == ids:
                    self.vinculos.setText(mensaje(frase))
                    self.vinculos.show()
            self.ventana.en_segundo_plano(lambda t: "\n".join(filter(None, (self.srv.alertas.de_documento(ids[0]),
                                                                                       self.srv.relaciones.resumen(ids[0])))),
                                          mostrar, silenciosa=True)

    def _vencimiento(self) -> None:
        ids = self.tabla.elegidos()
        if len(ids) != 1:
            self.estado.setText(tr("Selecciona un único documento para anotar cuándo vence."))
        elif (ficha := fichas(self.srv.bd).get(ids[0])):
            ya = self.srv.alertas.listar(documento_id=ids[0])
            if DialogoAlerta(self, self.srv, ya[0] if ya else None, ficha).exec():
                self._ver_vinculos()

    def _relacionados(self) -> None:
        ids = self.tabla.elegidos()
        if len(ids) != 1:
            self.estado.setText(tr("Selecciona un único documento para ver los que están relacionados."))
        elif (ficha := fichas(self.srv.bd).get(ids[0])):
            DialogoRelacionados(self, self.srv, ficha).exec()
            self._ver_vinculos()

    def _con_ruta(self, accion) -> None:
        for doc_id in self.tabla.elegidos()[:1]:
            try:
                accion(self, self.srv.biblioteca.fisica(self.srv.organizador.documento(doc_id).ruta))
            except Exception as e:
                avisar_error(self, e)

    def _lote(self, funcion, verbo: str) -> None:
        def fin(r):
            self._listar()
            resumir(self, r, verbo)
        self.ventana.en_segundo_plano(funcion, fin)

    def _mover(self) -> None:
        ids = self.tabla.elegidos()
        if not ids:
            return
        carpeta, ok = QInputDialog.getItem(self, tr("Mover documentos"), tr("Carpeta (puedes escribir una nueva):"),
                                           self.srv.biblioteca.carpetas(), 0, True)
        if ok and confirmar_movimiento(self, len(ids), tr("su carpeta actual en la biblioteca"), carpeta):
            self._lote(lambda t: self.srv.organizador.mover(ids, carpeta, t.progreso), tr("Movidos"))

    def _editar(self) -> None:
        ids = self.tabla.elegidos()
        if len(ids) != 1:
            self.estado.setText(tr("Selecciona un único documento para editar sus datos."))
            return
        try:
            nombre = Path(self.srv.organizador.documento(ids[0]).ruta).name
            datos = self.srv.bandeja.datos_documento(ids[0])
        except Exception as e:
            return avisar_error(self, e)
        if DialogoDatos(self, nombre, datos, lambda d: self.srv.bandeja.editar_documento(ids[0], d)).exec():
            self._listar()

    def _renombrar(self) -> None:
        ids = self.tabla.elegidos()
        if len(ids) != 1:
            self.estado.setText(tr("Selecciona un único documento para renombrarlo."))
            return
        try:
            actual = Path(self.srv.organizador.documento(ids[0]).ruta).name
        except Exception as e:
            return avisar_error(self, e)
        nombre, ok = QInputDialog.getText(self, tr("Renombrar"), tr("Nuevo nombre:"), text=actual)
        if ok and nombre.strip() != actual:
            self.ventana.en_segundo_plano(lambda t: self.srv.organizador.renombrar(ids[0], nombre.strip()),
                                          lambda _: self._listar())

    def _papelera(self) -> None:
        ids = self.tabla.elegidos()
        if ids and confirmar(self, tr(t"¿Enviar {len(ids)} documento(s) a la papelera?\n\n"
                                   t"Podrás restaurarlos desde Recuperación.")):
            self._lote(lambda t: self.srv.organizador.a_papelera(ids, t.progreso), tr("Enviados a la papelera"))
