"""Bandeja de entrada: lista de archivos y ficha con la propuesta de cada uno."""
from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QLineEdit, QMenu, QPlainTextEdit,
                               QPushButton, QScrollArea, QSplitter, QVBoxLayout, QWidget)

from ..database.models import EstadoEntrada
from ..documents.document_reader import previa
from ..errors import ErrorGestor
from ..i18n import mensaje, tr
from ..organization.coherence import FAMILIA, nombre_claro, nombre_final
from ..people.people_manager import RELACIONADA, TITULAR
from .common import (Pagina, Tabla, Valor, abrir_documento, avisar_error, boton, confirmar, confirmar_movimiento, fila,
                     mostrar_en_explorador, resumir, tamano, texto)

MAXIMO = 2000
CONFIANZAS = {"alta": 0, "media": 1, "baja": 2}
ESTADOS = {EstadoEntrada.NUEVO: "Pendiente", EstadoEntrada.ANALIZADO: "Propuesta lista", EstadoEntrada.ERROR: "Error",
           EstadoEntrada.EXCLUIDO: "Excluido de la IA", EstadoEntrada.POSPUESTO: "Pospuesto",
           EstadoEntrada.RECHAZADO: "Rechazado", EstadoEntrada.INCORPORADO: "Ya en la biblioteca"}
TERMINADOS = (EstadoEntrada.RECHAZADO, EstadoEntrada.INCORPORADO)


def personas_a_texto(personas: list[dict]) -> str:
    return "; ".join(f"{p['nombre']} ({tr(p['rol'])})" for p in personas)


def texto_a_personas(contenido: str) -> list[dict]:
    """«Ana Ruiz; Luis Gil (relacionada)». Sin indicación, titular."""
    salida = []
    for trozo in re.split("[;；]", contenido):
        rol = RELACIONADA if re.search(r"[(（]\s*(?:relacionad[ao]|related|相关)\s*[)）]", trozo, re.I) else TITULAR
        nombre = " ".join(re.sub(r"[(（].*?[)）]", " ", trozo).split())
        if nombre:
            salida.append({"nombre": nombre, "rol": rol})
    return salida


def fecha_a_texto(iso: str | None) -> str:
    return "/".join(reversed(iso.split("-"))) if iso else ""


def texto_a_fecha(contenido: str) -> str | None:
    """DD/MM/AAAA a ISO; si no encaja se devuelve tal cual y lo rechaza la validación."""
    m = re.fullmatch(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", contenido.strip())
    return f"{m[3]}-{int(m[2]):02}-{int(m[1]):02}" if m else contenido.strip() or None


class PaginaEntrada(Pagina):
    def __init__(self, ventana):
        super().__init__(ventana, tr("Bandeja de entrada"),
                         tr("Nada entra en la biblioteca hasta que lo apruebas. Al aprobar se guarda una copia y el "
                         "original se queda donde está."))
        self.entradas, self._mostrada = {}, None
        self._ficha: tuple | None = None  # (entrada mostrada, contenido con el que se abrió su ficha)
        self.tabla = Tabla([tr("Archivo"), tr("Estado"), tr("Confianza"), tr("Carpeta propuesta"), tr("Nombre nuevo")], 4)
        self.tabla.maximo = MAXIMO
        self.tabla.ordenable(self._listar)
        self.tabla.itemSelectionChanged.connect(self._mostrar_ficha)
        self.tabla.doubleClicked.connect(lambda: self._abrir())
        self.ver_todo = QCheckBox(tr("Mostrar también rechazados y ya incorporados"))
        self.ver_todo.toggled.connect(lambda: self._listar())

        divisor = QSplitter(Qt.Orientation.Horizontal)
        divisor.addWidget(self.tabla)
        divisor.addWidget(self._crear_ficha())
        divisor.setSizes([620, 340])
        divisor.setStretchFactor(0, 1)  # al ampliar la ventana crece la lista
        divisor.setChildrenCollapsible(False)
        self.caja.addWidget(divisor, 1)
        self.estado = texto("")
        self.caja.addLayout(fila(self.estado, None, self.ver_todo))

        otras = QPushButton(tr("Más acciones"))
        menu = QMenu(otras)
        for rotulo, accion in (
                (tr("Abrir"), self._abrir), (tr("Mostrar en el Explorador"), self._ubicar),
                (tr("Ver qué se enviaría a la IA"), self._ver_envio), (tr("Repetir el análisis (tiene coste)"), self._repetir),
                (None, None), (tr("Posponer"), lambda: self._marcar(EstadoEntrada.POSPUESTO)),
                (tr("Rechazar"), lambda: self._marcar(EstadoEntrada.RECHAZADO)),
                (tr("No enviar nunca a la IA"), lambda: self._marcar(EstadoEntrada.EXCLUIDO)),
                (tr("Devolver a pendientes"), lambda: self._marcar(EstadoEntrada.NUEVO)),
                (None, None), (tr("Aprobar y MOVER (quita el original)…"), lambda: self._aprobar(False))):
            menu.addAction(rotulo).triggered.connect(lambda _=False, a=accion: a()) if rotulo else menu.addSeparator()
        otras.setMenu(menu)
        self.caja.addLayout(fila(
            boton(tr("Actualizar"), self.sincronizar), boton(tr("Analizar con IA"), self._analizar), otras, None,
            boton(tr("Aprobar confianza alta…"), self._aprobar_altas),
            boton(tr("Aprobar y copiar"), lambda: self._aprobar(True), True)))
        self._reintento = QTimer(self, singleShot=True, interval=5000)
        self._reintento.timeout.connect(self._reintentar)

    # --- ficha ------------------------------------------------------------------------
    def _crear_ficha(self) -> QWidget:
        contenido = QWidget()
        caja = QVBoxLayout(contenido)
        self.nombre, self.aviso = texto("", "subtitulo"), texto("", "aviso")
        self.vista = texto("")
        self.vista.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.explicacion = texto("")
        self.carpeta = QComboBox(editable=True)
        self.carpeta.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.carpeta.setToolTip(tr("Puedes escribir una subcarpeta nueva, por ejemplo 06_VIVIENDA/Luz"))
        self.campos = {c: QLineEdit() for c in ("nombre", "tipo_documental", "asunto", "organismo", "fecha_documento", "personas")}
        self.campos["fecha_documento"].setPlaceholderText(tr("DD/MM/AAAA"))
        self.campos["personas"].setPlaceholderText(tr("Ana Ruiz; Luis Gil (relacionada)"))
        self.formulario = QFormLayout()
        self.formulario.addRow(tr("Carpeta"), self.carpeta)
        self.campos["nombre"].setToolTip(tr("Nombre que tendrá en la biblioteca. El original no se cambia al copiar."))
        for rotulo, clave in ((tr("Nombre"), "nombre"), (tr("Tipo"), "tipo_documental"), (tr("Asunto"), "asunto"), (tr("Organismo"), "organismo"),
                              (tr("Fecha"), "fecha_documento"), (tr("Personas"), "personas")):
            self.formulario.addRow(rotulo, self.campos[clave])
        for w in (self.nombre, self.aviso):
            caja.addWidget(w)
        caja.addLayout(self.formulario)
        caja.addWidget(self.explicacion)
        caja.addWidget(self.vista)
        caja.addStretch()
        self.ficha = QScrollArea(widgetResizable=True)
        self.ficha.setMinimumWidth(340)
        self.ficha.setWidget(contenido)
        return self.ficha

    def _leer_ficha(self) -> dict[str, str]:
        return {"carpeta": self.carpeta.currentText().strip(), **{c: w.text().strip() for c, w in self.campos.items()}}

    def _guardar_borrador(self) -> bool:
        """Guarda lo escrito en la ficha abierta. Si algo no es válido, avisa y guarda el resto."""
        if not self._ficha:
            return True
        e, abierta = self._ficha
        escrito, actual = self._leer_ficha(), self.entradas.get(e.id)
        cambios = {c: v for c, v in escrito.items() if v != abierta[c]}
        if not cambios.get("carpeta", "x"):
            del cambios["carpeta"]
        # Si el archivo ya no está o su contenido es otro, lo escrito no le corresponde.
        if not cambios or actual is None or actual.sha256 != e.sha256:
            return True
        if "fecha_documento" in cambios:
            cambios["fecha_documento"] = texto_a_fecha(cambios["fecha_documento"])
        if "personas" in cambios:
            cambios["personas"] = texto_a_personas(cambios["personas"])
        self._ficha = (e, escrito)
        errores = []
        for campo in ("carpeta", "nombre", "fecha_documento"):  # los únicos que pueden no ser válidos
            if campo in cambios:
                try:
                    self.entradas = self._en_orden(self.srv.bandeja.modificar([e.id], {campo: cambios.pop(campo)}))
                except ErrorGestor as error:
                    errores.append(mensaje(error))
        if cambios:
            self.entradas = self._en_orden(self.srv.bandeja.modificar([e.id], cambios))
        self._repintar()
        if errores:
            avisar_error(self, ErrorGestor(tr(t"{Path(e.ruta).name}: no se ha guardado un dato. ") + " ".join(errores)))
        return not errores

    def _en_orden(self, nuevas: dict) -> dict:
        return {i: nuevas[i] for i in self.entradas if i in nuevas}

    def salir(self) -> None:
        self._guardar_borrador()

    def _mostrar_ficha(self) -> None:
        self._guardar_borrador()
        self._ficha = None
        ids = self.tabla.elegidos()
        self.vista.clear()
        self._mostrada = ids[0] if len(ids) == 1 else None
        self.ficha.setEnabled(bool(ids))
        for campo in self.campos.values():
            campo.setEnabled(len(ids) == 1)
            campo.clear()
        self.explicacion.clear()
        self.aviso.hide()
        self.carpeta.setCurrentText("")
        if len(ids) != 1:
            self.nombre.setText(tr(t"{len(ids)} archivos seleccionados") if ids else tr("Selecciona un archivo"))
            if ids:
                self.explicacion.setText(tr("Escribe una carpeta para usarla en todos, o déjala vacía para respetar la "
                                         "propuesta de cada uno."))
            return
        e = self.entradas[ids[0]]
        p = e.propuesta or {}
        self.nombre.setText(Path(e.ruta).name)
        self.aviso.setText(mensaje(e.aviso))
        self.aviso.setVisible(bool(e.aviso))
        self.carpeta.setCurrentText(p.get("carpeta", ""))
        self.campos["nombre"].setText(nombre_final(Path(e.ruta).name, p))
        for clave in ("tipo_documental", "asunto", "organismo"):
            self.campos[clave].setText(p.get(clave) or "")
        self.campos["fecha_documento"].setText(fecha_a_texto(p.get("fecha_documento")))
        self.campos["personas"].setText(personas_a_texto(p.get("personas", [])))
        for campo in self.campos.values():
            campo.setCursorPosition(0)  # en un texto largo interesa el principio
        lineas = [f"{tamano(e.tamano)} · {tr(ESTADOS[e.estado])}"]
        if p.get("confianza"):
            lineas += [tr(t"Confianza: {tr(p['confianza'].capitalize()).lower()}"), tr(t"Motivo: {mensaje(p['motivo'])}"), tr(t"Resumen: {p['resumen']}")]
        if p.get("nota"):
            lineas.append(("⚠ " if p.get("revisar") else "") + mensaje(p["nota"]))
        if not nombre_claro(self.campos["nombre"].text()):
            lineas.append(tr("⚠ El nombre no dice qué es: rellena el tipo y el asunto, o escribe tú un nombre."))
        if p.get("fecha_dudosa"):
            lineas.append(tr("⚠ La fecha es dudosa: compruébala."))
        self.explicacion.setText("\n".join(lineas))
        self.ventana.en_segundo_plano(lambda t: "\n".join(filter(None, (self.srv.duplicados.de_entrada(e.id),
                                                                    self.srv.relaciones.de_entrada(e.id)))),
                                      lambda frase: self._avisar_duplicado(e, frase), silenciosa=True)
        self._ficha = (e, self._leer_ficha())
        self.ventana.en_segundo_plano(lambda t: previa(Path(e.ruta)),
                                      lambda png: self._mostrar_vista(e.id, png), silenciosa=True)

    def _avisar_duplicado(self, e, frase: str) -> None:
        if frase and self._mostrada == e.id:
            self.aviso.setText("\n".join(filter(None, (mensaje(e.aviso), mensaje(frase)))))
            self.aviso.show()

    def _mostrar_vista(self, entrada_id: int, png: bytes | str) -> None:
        if self._mostrada != entrada_id:
            return
        self.vista.setAlignment(Qt.AlignmentFlag.AlignLeft if isinstance(png, str) else Qt.AlignmentFlag.AlignCenter)
        if isinstance(png, str):
            self.vista.setText(tr(png))
        else:
            mapa = QPixmap()
            mapa.loadFromData(png)
            self.vista.setPixmap(mapa.scaledToWidth(min(300, mapa.width()), Qt.TransformationMode.SmoothTransformation))

    def _guardar_ficha(self, ids: list[int]) -> bool:
        """Guarda la ficha antes de aprobar. False si algo no es válido o el usuario se lo piensa."""
        if len(ids) > 1:
            carpeta = self.carpeta.currentText().strip()
            try:
                if carpeta:
                    self.entradas = self._en_orden(self.srv.bandeja.modificar(ids, {"carpeta": carpeta}))
                    self._repintar()
                return True
            except Exception as e:
                avisar_error(self, e)
                return False
        abierta, escrito = self._ficha[1], self._leer_ficha()
        if not self._guardar_borrador():
            return False
        e = self.entradas[ids[0]]
        p = e.propuesta or {}
        queda = {"carpeta": p.get("carpeta", ""), "nombre": nombre_final(Path(e.ruta).name, p)}
        # Al corregir la persona o el tipo pueden cambiar la carpeta o el nombre: nunca en silencio.
        if any(escrito[c] == abierta[c] != queda[c] for c in queda):
            self._mostrar_ficha()
            return confirmar(self, tr(t"Con los datos que has escrito se guardará como:\n\n{queda['carpeta']}/{queda['nombre']}"
                                   t"\n\n¿Aprobar?"))
        return True

    # --- lista ------------------------------------------------------------------------
    def refrescar(self) -> None:
        carpetas = self.srv.biblioteca.carpetas()
        actual = self.carpeta.currentText()
        self.carpeta.clear()
        self.carpeta.addItems(carpetas)
        self.carpeta.setCurrentText(actual)
        self.sincronizar()

    def sincronizar(self) -> None:
        self.estado.setText(tr("Buscando archivos…"))
        self.ventana.en_segundo_plano(lambda t: self.srv.bandeja.sincronizar(), self._recibir, silenciosa=True,
                                      al_fallar=lambda e: self.estado.setText(mensaje(e)))

    def _reintentar(self) -> None:
        if self.isVisible() and not self.ventana.ocupada:
            self.sincronizar()

    def _recibir(self, bandeja) -> None:
        anteriores = self.entradas
        self.entradas, self._inestables = {e.id: e for e in bandeja.entradas}, bandeja.inestables
        # Si nada ha cambiado no se toca la ficha: el usuario puede estar escribiendo en ella.
        if anteriores and self._firma(anteriores) == self._firma(self.entradas):
            self._resumir_estado()
        else:
            self._listar()
        if bandeja.inestables:
            self._reintento.start()

    @staticmethod
    def _firma(entradas: dict) -> list:
        return [(e.id, e.sha256, e.estado, e.propuesta, e.aviso) for e in entradas.values()]

    def _visibles(self) -> list:
        return [e for e in self.entradas.values() if self.ver_todo.isChecked() or e.estado not in TERMINADOS]

    def _listar(self) -> None:
        elegidos, visibles = set(self.tabla.elegidos()), self._visibles()
        filas = [(e.id, self._valores(e)) for e in visibles]
        self.tabla.blockSignals(True)
        self.tabla.llenar(filas)
        self.tabla.seleccionar(elegidos)
        self.tabla.blockSignals(False)
        self._mostrar_ficha()
        self._resumir_estado()

    @staticmethod
    def _valores(e) -> list[str]:
        p, archivo = e.propuesta or {}, Path(e.ruta).name
        nuevo, confianza = nombre_final(archivo, p), p.get("confianza", "")
        return [archivo, tr(ESTADOS[e.estado]), Valor(tr(confianza.capitalize()), CONFIANZAS.get(confianza, 3)), p.get("carpeta", ""),
                nuevo if nuevo != archivo else ""]

    def _repintar(self) -> None:
        """Actualiza las filas sin tocar la selección: corregir un documento puede cambiar otros parecidos."""
        for i in range(self.tabla.rowCount()):
            e = self.entradas.get(self.tabla.item(i, 0).data(Qt.ItemDataRole.UserRole))
            for j, valor in enumerate(self._valores(e)) if e else ():
                self.tabla.item(i, j).setText(str(valor))
                self.tabla.item(i, j).setToolTip(str(valor))

    def _resumir_estado(self) -> None:
        total = len(self._visibles())
        partes = [tr(t"{total} archivos")]
        if total > MAXIMO:
            partes.append(tr(t"se muestran {MAXIMO}"))
        if self._inestables:
            partes.append(tr(t"{self._inestables} todavía copiándose o bloqueados"))
        if not self.srv.config.nombre_titular and any((e.propuesta or {}).get("carpeta", "").startswith(FAMILIA)
                                                      for e in self._visibles()):
            partes.append(tr("escribe tu nombre en Configuración para que lo tuyo vaya a 01_PERSONAL"))
        self.estado.setText(" · ".join(partes))

    # --- acciones ---------------------------------------------------------------------
    def _elegidos(self) -> list[int]:
        ids = self.tabla.elegidos()
        if not ids:
            self.estado.setText(tr("Selecciona antes uno o varios archivos."))
        return ids

    def _abrir(self) -> None:
        for i in self._elegidos()[:1]:
            abrir_documento(self, Path(self.entradas[i].ruta))

    def _ubicar(self) -> None:
        for i in self._elegidos()[:1]:
            mostrar_en_explorador(Path(self.entradas[i].ruta))

    def _marcar(self, estado: str) -> None:
        ids = self._elegidos()
        if ids:
            self._guardar_borrador()
            self.srv.bandeja.marcar(ids, estado)
            self.sincronizar()

    def _ver_envio(self) -> None:
        def mostrar(contenido):
            dialogo = QDialog(self)
            dialogo.setWindowTitle(tr("Contenido que se enviaría a la IA"))
            dialogo.resize(760, 600)
            caja = QVBoxLayout(dialogo)
            caja.addWidget(QPlainTextEdit(mensaje(contenido) if contenido.startswith("Este documento NO") else contenido, readOnly=True))
            dialogo.exec()
        for i in self._elegidos()[:1]:
            self.ventana.en_segundo_plano(lambda t: self.srv.bandeja.previsualizar_envio(i), mostrar)

    def _repetir(self) -> None:
        ids = self._elegidos()
        if ids and confirmar(self, tr(t"Se volverán a enviar {len(ids)} documento(s) a la IA, con su coste, y se "
                                   t"sustituirán las propuestas actuales. ¿Continuar?")):
            self._lanzar_analisis(ids, True)

    def _analizar(self) -> None:
        self._guardar_borrador()
        # Sin selección se analiza todo lo pendiente; así se reanuda también un análisis pausado.
        ids = self.tabla.elegidos() or [e.id for e in self._visibles()]
        pendientes = [i for i in ids if self.entradas[i].estado in (EstadoEntrada.NUEVO, EstadoEntrada.ERROR)]
        if not pendientes:
            self.estado.setText(tr("No hay archivos pendientes de analizar en la selección."))
            return
        if len(pendientes) > 10 and not confirmar(
                self, tr(t"Se enviará el texto de {len(pendientes)} documentos al proveedor de IA. Coste máximo "
                      t"aproximado: {len(pendientes) * self.srv.ia.estimar(self.srv.config.ia_max_caracteres + 5000):.2f} "
                      t"USD. Puedes pausar con «Cancelar» y seguir luego. ¿Continuar?")):
            return
        self._lanzar_analisis(pendientes, False)

    def _lanzar_analisis(self, ids: list[int], repetir: bool) -> None:
        def fin(r):
            self.sincronizar()
            resumir(self, r, tr("Analizados"))
        self.ventana.en_segundo_plano(
            lambda t: self.srv.bandeja.analizar(ids, t.progreso, t.cancelada, repetir), fin, cancelable=True)

    def _aprobar(self, copiar: bool) -> None:
        ids = self._elegidos()
        if not ids or not self._guardar_ficha(ids):
            return
        if not copiar and not confirmar_movimiento(self, len(ids), self.srv.config.carpeta_origen, tr("la biblioteca")):
            return
        self._ejecutar_aprobacion(ids, copiar)

    def _aprobar_altas(self) -> None:
        self._guardar_borrador()
        altas = [e for e in self.srv.bandeja.confianza_alta() if e.id in self.entradas]
        if not altas:
            self.estado.setText(tr("No hay propuestas de confianza alta con fecha segura."))
            return
        lista = "\n".join(f"• {Path(e.ruta).name} → {e.propuesta['carpeta']}/{nombre_final(Path(e.ruta).name, e.propuesta)}" for e in altas[:15])
        resto = tr(t"\n… y {len(altas) - 15} más") if len(altas) > 15 else ""
        if confirmar(self, tr(t"Se copiarán a la biblioteca {len(altas)} documentos:\n\n{lista}{resto}\n\n¿Aprobar?")):
            self._ejecutar_aprobacion([e.id for e in altas], True)

    def _ejecutar_aprobacion(self, ids: list[int], copiar: bool) -> None:
        def fin(r):
            self.refrescar()
            resumir(self, r, tr("Incorporados"))
        self.ventana.en_segundo_plano(lambda t: self.srv.bandeja.aprobar(ids, copiar, t.progreso), fin)
