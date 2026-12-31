"""Buscador inteligente: búsqueda local, ayuda de la IA y respuestas con sus fuentes."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QFrame, QLineEdit, QVBoxLayout, QWidget

from ..errors import ErrorGestor
from ..i18n import mensaje, tr
from ..search.search_engine import Busqueda
from .common import (Pagina, Tabla, abrir_documento, avisar_error, boton, confirmar, cuantos, dia, fila,
                     mostrar_en_explorador, texto)
from .preview import con_vista
from .relations_window import DialogoRelacionados

MAXIMO = 500


class PaginaBuscador(Pagina):
    def __init__(self, ventana):
        super().__init__(ventana, tr("Buscador inteligente"),
                         tr("Escribe como hablas: «última analítica de Ana», «facturas de luz de 2025», «contrato del piso». "
                         "Busca también dentro del texto de los documentos."))
        self.busqueda: Busqueda | None = None
        self._turno = 0
        self.frase = QLineEdit(placeholderText=tr("¿Qué documento buscas?"), clearButtonEnabled=True)
        self.frase.returnPressed.connect(self._buscar)
        self.b_ia = boton(tr("Buscar o preguntar con IA"), self._con_ia)
        self.b_ia.setToolTip(tr("Entiende mejor la frase y puede responder preguntas. Tiene un pequeño coste."))
        self.caja.addLayout(fila(self.frase, boton(tr("Buscar"), self._buscar, True), self.b_ia))
        self.entendido = texto("")
        self.caja.addWidget(self.entendido)

        self.marco = QFrame()
        self.marco.setObjectName("tarjeta")
        self.respuesta = QVBoxLayout(self.marco)
        self.marco.hide()
        self.caja.addWidget(self.marco)

        self.tabla = Tabla([tr("Nombre"), tr("Fecha doc."), tr("Personas"), tr("Carpeta"), tr("Por qué aparece")])
        self.tabla.maximo = MAXIMO
        self.tabla.ordenable()
        self.tabla.doubleClicked.connect(lambda: self._abrir())
        self.tabla.itemSelectionChanged.connect(self._detalle)
        divisor, casilla, self.panel = con_vista(self.tabla, ventana, self._para_ver)
        self.caja.addWidget(divisor, 1)
        self.estado = texto("")
        pie = fila(self.estado, casilla)
        pie.setStretch(0, 1)
        self.caja.addLayout(pie)
        self.b_leer = boton(tr("Leer documentos pendientes"), self._leer)
        self.b_leer.hide()
        self.caja.addLayout(fila(boton(tr("Abrir"), self._abrir), boton(tr("Mostrar en el Explorador"), self._ubicar),
                                 boton(tr("Relacionados…"), self._relacionados), None, self.b_leer))

    def refrescar(self) -> None:
        self.frase.setFocus()
        self.ventana.en_segundo_plano(lambda t: len(self.srv.buscador.sin_leer()), self._pendientes, silenciosa=True)
        if self.busqueda:  # los documentos han podido cambiar mientras se estaba en otra pantalla
            consulta = self.busqueda.interpretacion
            self._en_silencio(lambda: self.srv.buscador.ejecutar(consulta))

    def _pendientes(self, n: int) -> None:
        self.b_leer.setVisible(n > 0)
        self.b_leer.setText(tr("Leer ") + cuantos(n, tr("documento pendiente"), tr("documentos pendientes")))
        self.b_leer.setToolTip(tr("Hasta que se lean, solo se encuentran por su nombre y su ficha. Se hace en tu equipo."))

    # --- buscar -----------------------------------------------------------------------
    def _en_silencio(self, funcion) -> None:
        self._turno += 1
        turno = self._turno
        self.ventana.en_segundo_plano(lambda t: funcion(), lambda b: self._mostrar(b) if turno == self._turno else None,
                                      silenciosa=True, al_fallar=lambda e: self.estado.setText(mensaje(e)))

    def _buscar(self) -> None:
        frase = self.frase.text().strip()
        if frase:
            self.marco.hide()
            self._en_silencio(lambda: self.srv.buscador.buscar(frase))

    def _mostrar(self, b: Busqueda, con_ia: bool = False) -> None:
        self.busqueda = b
        lineas = [tr(t"He entendido: {mensaje(b.interpretacion.explicar())}"), *map(mensaje, b.avisos)]
        if b.interpretacion.pregunta and not con_ia:
            lineas.append(tr("Parece una pregunta. Estos son los documentos; para que te la responda, pulsa «Buscar o preguntar con IA»."))
        self.entendido.setText("\n".join(lineas))
        self.tabla.orden = None  # cada búsqueda trae su propio orden
        self.tabla._flecha()
        self.tabla.llenar([(r.ficha.id, [r.ficha.nombre, dia(r.ficha.doc.fecha_documento), r.ficha.nombres, r.ficha.carpeta, mensaje(r.motivo)])
                           for r in b.resultados])
        self._contar()

    def _contar(self) -> None:
        n = len(self.busqueda.resultados) if self.busqueda else 0
        self.estado.setText(cuantos(n, tr("documento"), tr("documentos")) + (tr(t" (se muestran los {MAXIMO} primeros)") if n > MAXIMO else "") if n else
                            tr("No se ha encontrado nada. Prueba con otra palabra o con menos.") if self.busqueda else "")

    def _detalle(self) -> None:
        ids = self.tabla.elegidos()
        r = next((r for r in self.busqueda.resultados if r.ficha.id == ids[0]), None) if len(ids) == 1 and self.busqueda else None
        self.estado.setText(f"{r.ficha.carpeta}/{r.ficha.nombre}\n{mensaje(r.motivo)}") if r else self._contar()

    # --- IA ---------------------------------------------------------------------------
    def _con_ia(self) -> None:
        frase = self.frase.text().strip()
        if not frase:
            return
        self._turno += 1  # descarta una búsqueda local que aún estuviera en marcha
        self.marco.hide()

        def entender(t):
            t.progreso(1, tr("Interpretando la búsqueda…"))
            b = self.srv.asistente.buscar(frase)
            return b, self.srv.asistente.preparar(frase, b) if b.interpretacion.pregunta else None

        def fin(resultado):
            b, envio = resultado
            self._mostrar(b, True)
            if envio is None:
                return
            if not envio.fichas:
                self._contestar(tr("Para responder haría falta leer algún documento, y no hay ninguno con texto que se pueda enviar."), [])
                return
            nombres = "\n".join(f"• {f.nombre}" for f in envio.fichas)
            fuera = tr(t"\n\n{envio.excluidos} más no se enviarán porque los has excluido de la IA.") if envio.excluidos else ""
            if confirmar(self, tr(t"Para responder se enviará a la IA el texto de estos documentos:\n\n{nombres}{fuera}\n\n"
                               t"Coste máximo aproximado: {envio.coste:.3f} USD. ¿Continuar?"), tr("Consultar los documentos")):
                self.ventana.en_segundo_plano(
                    lambda t: t.progreso(1, tr("Leyendo los documentos para responder…")) or self.srv.asistente.responder(envio),
                    lambda r: self._contestar(mensaje(r.texto) if r.encontrada else tr(t"No he encontrado la respuesta en tus documentos. {r.texto}"),
                                              r.fuentes))
        self.ventana.en_segundo_plano(entender, fin)

    def _contestar(self, contenido: str, fuentes: list) -> None:
        while self.respuesta.count():
            viejo = self.respuesta.takeAt(0).widget()
            viejo.hide()
            viejo.deleteLater()
        principal = texto(contenido, "subtitulo")
        principal.setTextInteractionFlags(principal.textInteractionFlags().TextSelectableByMouse)
        self.respuesta.addWidget(principal)
        for f, cita, comprobada in fuentes[:4]:
            linea = QWidget()
            caja = fila(boton(tr(t"Abrir {f.nombre if len(f.nombre) < 45 else f.nombre[:30] + '…' + f.nombre[-12:]}"),
                              lambda f=f: self._abrir_ficha(f)),
                        texto(f"«{cita}»" + ("" if comprobada else tr("  ⚠ Esta cita no aparece tal cual en el documento: compruébala."))))
            caja.setContentsMargins(0, 0, 0, 0)
            caja.setStretch(1, 1)
            linea.setLayout(caja)
            self.respuesta.addWidget(linea)
        self.respuesta.addWidget(texto(tr("Respuesta de la IA a partir de tus documentos. Comprueba el original antes de fiarte de "
                                       "un dato importante.")))
        self.marco.show()

    # --- acciones ---------------------------------------------------------------------
    def _para_ver(self) -> list:
        ids = self.tabla.elegidos()
        fichas = [r.ficha for r in self.busqueda.resultados if r.ficha.id == ids[0]] if len(ids) == 1 and self.busqueda else []
        return [(f.nombre, Path(self.srv.biblioteca.fisica(f.doc.ruta))) for f in fichas]

    def _elegida(self):
        ids = self.tabla.elegidos()
        if not ids:
            self.estado.setText(tr("Selecciona antes un documento."))
            return None
        return next(r.ficha for r in self.busqueda.resultados if r.ficha.id == ids[0])

    def _abrir_ficha(self, f) -> None:
        try:
            abrir_documento(self, self.srv.biblioteca.fisica(self.srv.organizador.documento(f.id).ruta))
        except Exception as e:
            avisar_error(self, e)

    def _abrir(self) -> None:
        if (f := self._elegida()):
            self._abrir_ficha(f)

    def _ubicar(self) -> None:
        if (f := self._elegida()):
            mostrar_en_explorador(self.srv.biblioteca.fisica(f.doc.ruta))

    def _relacionados(self) -> None:
        if (f := self._elegida()):
            DialogoRelacionados(self, self.srv, f).exec()

    def _leer(self) -> None:
        def fin(resultado):
            leidos, problemas = resultado
            self.refrescar()
            if problemas:
                avisar_error(self, ErrorGestor(tr(t"Leídos: {leidos}. No se han podido leer {len(problemas)}:\n\n") + "\n".join(map(mensaje, problemas[:10]))))
        self.ventana.en_segundo_plano(lambda t: self.srv.buscador.leer_pendientes(t.progreso, t.cancelada), fin,
                                      al_cancelar=self.refrescar, cancelable=True)
