"""Relaciones y versiones: revisar propuestas, enlazar a mano y ver lo vinculado a un documento."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QComboBox, QDialog, QLineEdit, QMenu, QPushButton, QVBoxLayout

from ..database.models import EstadoRelacion, TipoRelacion
from ..documents.catalog import Ficha
from ..i18n import mensaje, tr
from ..relations.relationship_manager import IA, PROGRAMA, Vinculo
from .common import (Pagina, Tabla, abrir_documento, avisar_error, boton, confirmar, cuantos, dia, fila,
                     informar, mostrar_comparacion, texto)
from .preview import con_vista

ESTADOS = {EstadoRelacion.PROPUESTA: "Por revisar", EstadoRelacion.CONFIRMADA: "Confirmada"}
RELACIONADOS, POSTERIOR, ANTERIOR = "Solo están relacionados", "Es una versión posterior", "Es una versión anterior"


def comparar(padre, srv, a: Ficha, b: Ficha) -> None:
    try:
        mostrar_comparacion(padre, srv.duplicados.comparar(a, b),
                            [(f.nombre, srv.biblioteca.fisica(f.doc.ruta)) for f in (a, b)])
    except Exception as e:
        avisar_error(padre, e)


def fecha_corta(f: Ficha) -> str:
    return dia(f.doc.fecha_documento) or tr("sin fecha")


class DialogoElegir(QDialog):
    """Elegir otro documento de la biblioteca y decir qué es respecto al actual."""

    def __init__(self, padre, srv, ficha: Ficha):
        super().__init__(padre)
        self.srv, self.ficha = srv, ficha
        self.setWindowTitle(tr("Enlazar con otro documento"))
        self.resize(720, 520)
        self.filtro = QLineEdit(placeholderText=tr("Escribe parte del nombre, la carpeta o el tipo…"))
        self._espera = QTimer(self, singleShot=True, interval=250)
        self._espera.timeout.connect(self._listar)
        self.filtro.textChanged.connect(lambda: self._espera.start())
        self.tabla = Tabla([tr("Nombre"), tr("Carpeta"), tr("Fecha doc.")])
        self.tabla.setSelectionMode(self.tabla.SelectionMode.SingleSelection)
        self.que_es = QComboBox()
        for opcion in (RELACIONADOS, POSTERIOR, ANTERIOR):
            self.que_es.addItem(tr(opcion), opcion)
        caja = QVBoxLayout(self)
        caja.addWidget(texto(ficha.nombre, "subtitulo"))
        for w in (self.filtro, self.tabla):
            caja.addWidget(w)
        caja.addLayout(fila(texto(tr("El que elijas…")), self.que_es, None, boton(tr("Cancelar"), self.reject),
                            boton(tr("Enlazar"), self.accept, True)))
        self._listar()

    def _listar(self) -> None:
        docs, _ = self.srv.organizador.listar(texto=self.filtro.text().strip())
        filas = []
        for d in docs:
            carpeta, _, nombre = d.ruta.removeprefix("bib://").rpartition("/")
            if d.id != self.ficha.id:
                filas.append((d.id, [nombre, carpeta, dia(d.fecha_documento)]))
        self.tabla.llenar(filas)

    def accept(self) -> None:
        if not (elegidos := self.tabla.elegidos()):
            return
        a, b = self.ficha.id, elegidos[0]
        if self.que_es.currentData() == ANTERIOR:
            a, b = b, a
        try:
            self.srv.relaciones.vincular(a, b, TipoRelacion.RELACION if self.que_es.currentData() == RELACIONADOS
                                         else TipoRelacion.VERSION)
        except Exception as e:
            return avisar_error(self, e)
        super().accept()


class DialogoRelacionados(QDialog):
    """Lo vinculado a un documento, con sus versiones."""

    def __init__(self, padre, srv, ficha: Ficha):
        super().__init__(padre)
        self.srv, self.ficha, self.vinculos = srv, ficha, {}
        self.setWindowTitle(tr("Documentos relacionados"))
        self.resize(940, 460)
        self.estado = texto("")
        self.tabla = Tabla([tr("Documento"), tr("Qué es"), tr("Fecha doc."), tr("Estado"), tr("Motivo")])
        self.tabla.setSelectionMode(self.tabla.SelectionMode.SingleSelection)
        self.tabla.doubleClicked.connect(lambda: self._abrir())
        caja = QVBoxLayout(self)
        caja.addWidget(texto(ficha.nombre, "subtitulo"))
        for w in (self.estado, self.tabla):
            caja.addWidget(w)
        caja.addLayout(fila(boton(tr("Abrir"), self._abrir), boton(tr("Comparar"), self._comparar),
                            boton(tr("Enlazar con otro…"), self._enlazar), None,
                            boton(tr("No están relacionados"), lambda: self._decidir(self.srv.relaciones.rechazar)),
                            boton(tr("Confirmar"), lambda: self._decidir(self.srv.relaciones.confirmar)),
                            boton(tr("Cerrar"), self.accept, True)))
        self._listar()

    def _listar(self) -> None:
        self.vinculos = {v.id: v for v in self.srv.relaciones.listar(documento_id=self.ficha.id)}
        self.tabla.llenar([(v.id, [v.otro(self.ficha.id).nombre, tr(v.papel(self.ficha.id)), fecha_corta(v.otro(self.ficha.id)),
                                   tr(ESTADOS[v.estado]), mensaje(v.motivo)]) for v in self.vinculos.values()])
        ultima = self.srv.relaciones.ultima_version(self.ficha.id)
        partes = [tr(t"Fecha del documento: {fecha_corta(self.ficha)}.")]
        if ultima:
            partes.append(tr(t"⚠ No es la última versión. La más reciente es «{ultima.nombre}»."))
        elif any(v.papel(self.ficha.id) == "Versión anterior" and v.estado == EstadoRelacion.CONFIRMADA
                 for v in self.vinculos.values()):
            partes.append(tr("Es la versión más reciente."))
        if not self.vinculos:
            partes.append(tr("Todavía no tiene documentos relacionados. Puedes enlazarlo a mano o buscarlos en «Relaciones»."))
        self.estado.setText(" ".join(partes))

    def _elegido(self) -> Vinculo | None:
        ids = self.tabla.elegidos()
        return self.vinculos.get(ids[0]) if ids else None

    def _abrir(self) -> None:
        if (v := self._elegido()):
            abrir_documento(self, self.srv.biblioteca.fisica(v.otro(self.ficha.id).doc.ruta))

    def _comparar(self) -> None:
        if (v := self._elegido()):
            comparar(self, self.srv, v.a, v.b)

    def _enlazar(self) -> None:
        if DialogoElegir(self, self.srv, self.ficha).exec():
            self._listar()

    def _decidir(self, accion) -> None:
        if (v := self._elegido()):
            try:
                accion([v.id])
            except Exception as e:
                avisar_error(self, e)
            self._listar()


class PaginaRelaciones(Pagina):
    def __init__(self, ventana):
        super().__init__(ventana, tr("Relaciones"),
                         tr("Documentos del mismo asunto y versiones de un mismo documento. El programa propone y tú decides. "
                         "Aquí nunca se mueve, sustituye ni borra ningún archivo."))
        self.vinculos: dict[int, Vinculo] = {}
        self.ver = QComboBox()
        for rotulo, estado in ((tr("Por revisar"), EstadoRelacion.PROPUESTA), (tr("Confirmadas"), EstadoRelacion.CONFIRMADA), (tr("Todas"), None)):
            self.ver.addItem(rotulo, estado)
        self.ver.currentIndexChanged.connect(lambda: self.refrescar())
        self.caja.addLayout(fila(boton(tr("Buscar relaciones"), self._buscar, True), boton(tr("Buscar con IA…"), self._buscar_ia),
                                 None, texto(tr("Mostrar")), self.ver))
        self.tabla = Tabla([tr("Documento"), tr("Qué es"), tr("Del documento"), tr("Motivo"), tr("Estado")], 0)
        self.tabla.ordenable()
        self.tabla.itemSelectionChanged.connect(self._detalle)
        self.tabla.doubleClicked.connect(lambda: self._comparar())
        divisor, casilla, self.panel = con_vista(self.tabla, ventana, self._para_ver)
        self.caja.addWidget(divisor, 1)
        self.estado = texto("")
        pie = fila(self.estado, casilla)
        pie.setStretch(0, 1)
        self.caja.addLayout(pie)
        cambiar, menu = QPushButton(tr("Corregir")), QMenu(self)
        for rotulo, tipo, invertir in ((tr("Solo están relacionados"), TipoRelacion.RELACION, False),
                                       (tr("El primero es una versión posterior del segundo"), TipoRelacion.VERSION, False),
                                       (tr("El primero es una versión anterior del segundo"), TipoRelacion.VERSION, True)):
            menu.addAction(rotulo).triggered.connect(lambda _=False, t=tipo, i=invertir: self._corregir(t, i))
        cambiar.setMenu(menu)
        self.caja.addLayout(fila(boton(tr("Comparar"), self._comparar), boton(tr("Abrir los dos"), self._abrir), cambiar, None,
                                 boton(tr("No están relacionados"), self._rechazar), boton(tr("Confirmar"), self._confirmar, True)))

    def refrescar(self) -> None:
        self.vinculos = {v.id: v for v in self.srv.relaciones.listar(self.ver.currentData())}
        # Se lee de izquierda a derecha: el primero es el posterior, que es el que interesa.
        self.tabla.llenar([(v.id, [v.b.nombre, tr("Versión posterior") if v.tipo == TipoRelacion.VERSION else tr("Relacionado"),
                                   v.a.nombre, mensaje(v.motivo), tr(ESTADOS[v.estado])]) for v in self.vinculos.values()])
        self._contar()

    def _contar(self) -> None:
        self.estado.setText(tr(t"{len(self.vinculos)} en la lista.") if self.vinculos else
                            tr("No hay nada que mostrar. «Buscar relaciones» no tiene coste; con IA se encuentran más."))

    def _para_ver(self) -> list:
        ids = self.tabla.elegidos()
        vinculos = [self.vinculos[ids[0]]] if len(ids) == 1 and ids[0] in self.vinculos else []
        return [(f.nombre, Path(self.srv.biblioteca.fisica(f.doc.ruta))) for v in vinculos for f in (v.b, v.a)]

    def _elegidos(self) -> list[Vinculo]:
        elegidos = [self.vinculos[i] for i in self.tabla.elegidos()]
        if not elegidos:
            self.estado.setText(tr("Selecciona antes una fila."))
        return elegidos

    def _detalle(self) -> None:
        ids = self.tabla.elegidos()
        if len(ids) != 1:
            return self._contar()
        v = self.vinculos[ids[0]]
        origen = {IA: tr(" Lo propone la IA."), PROGRAMA: tr(" Lo propone el programa.")}.get(v.origen, "")
        self.estado.setText(f"{v.b.carpeta}/{v.b.nombre} ({fecha_corta(v.b)})\n{v.a.carpeta}/{v.a.nombre} ({fecha_corta(v.a)})\n"
                            f"{mensaje(v.motivo)}.{origen}".replace("..", "."))

    # --- buscar -----------------------------------------------------------------------
    def _encontradas(self, n: int) -> None:
        self.ver.setCurrentIndex(0)
        self.refrescar()
        informar(self, cuantos(n, tr("propuesta nueva"), tr("propuestas nuevas")) + tr(" para revisar.") if n else tr("No se han encontrado relaciones nuevas."))

    def _buscar(self) -> None:
        self.ventana.en_segundo_plano(lambda t: self._leer(t) or self.srv.relaciones.buscar_local(), self._encontradas,
                                      al_cancelar=self.refrescar, cancelable=True)

    def _leer(self, t) -> None:
        """Sin el texto no se pueden comparar ni comprobar las palabras prohibidas."""
        self.srv.buscador.leer_pendientes(t.progreso, t.cancelada)

    def _buscar_ia(self) -> None:
        def preguntar(previsto):
            numero, fuera, coste = previsto
            if not numero:
                informar(self, tr("La IA ya ha revisado todos los documentos con datos. No hay nada nuevo que enviar."))
            elif confirmar(self, tr(t"Se enviarán a la IA {cuantos(numero, tr("ficha de documento"), tr("fichas de documentos"))} y, para compararlas, las de otros ya "
                                 t"revisados: tipo, asunto, emisor, fecha, personas, nombre del archivo y resumen. "
                                 t"No se envía su contenido.\n\n")
                                 + (tr(t"{fuera} quedan fuera porque los has excluido de la IA o no se ha podido leer su texto para comprobarlo.\n") if fuera else "")
                                 + tr(t"Coste máximo aproximado: {coste:.3f} USD.\n\n¿Continuar?")):
                self.ventana.en_segundo_plano(lambda t: self.srv.relaciones.buscar_ia(t.progreso, t.cancelada),
                                              self._encontradas, al_cancelar=self.refrescar, cancelable=True)
        self.ventana.en_segundo_plano(lambda t: self.srv.ia.comprobar_activa() or self._leer(t) or self.srv.relaciones.previsto_ia(),
                                      preguntar, al_cancelar=self.refrescar, cancelable=True)

    # --- decidir ----------------------------------------------------------------------
    def _hacer(self, accion) -> None:
        try:
            accion()
        except Exception as e:
            avisar_error(self, e)
        self.refrescar()

    def _confirmar(self) -> None:
        if (elegidos := self._elegidos()):
            self._hacer(lambda: self.srv.relaciones.confirmar([v.id for v in elegidos]))

    def _rechazar(self) -> None:
        elegidos = self._elegidos()
        firmes = sum(v.estado == EstadoRelacion.CONFIRMADA for v in elegidos)
        if elegidos and (not firmes or confirmar(self, tr(t"{firmes} ya estaban confirmadas. ¿Quitarlas de todos modos? "
                                                       t"No se volverán a proponer."))):
            self._hacer(lambda: self.srv.relaciones.rechazar([v.id for v in elegidos]))

    def _corregir(self, tipo: str, invertir: bool) -> None:
        elegidos = self._elegidos()
        if len(elegidos) == 1:
            self._hacer(lambda: self.srv.relaciones.corregir(elegidos[0].id, tipo, invertir))
        elif elegidos:
            self.estado.setText(tr("Selecciona una sola fila para corregirla."))

    def _comparar(self) -> None:
        for v in self._elegidos()[:1]:
            comparar(self, self.srv, v.a, v.b)

    def _abrir(self) -> None:
        for v in self._elegidos()[:1]:
            for f in (v.a, v.b):
                abrir_documento(self, self.srv.biblioteca.fisica(f.doc.ruta))
