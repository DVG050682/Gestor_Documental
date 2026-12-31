"""Reorganización: ver el plan, elegir qué se hace, ejecutarlo y poder volver atrás."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QFrame, QPlainTextEdit,
                               QVBoxLayout)

from ..database.models import EstadoPlan
from ..i18n import mensaje, tr
from ..organization.reorganization import Movimiento
from .common import Pagina, Tabla, boton, confirmar, fecha, fila, informar, resumir, texto
from .preview import con_vista

ESTADOS = {EstadoPlan.EN_CURSO: "a medias", EstadoPlan.COMPLETADO: "terminada", EstadoPlan.REVERTIDO: "deshecha",
           EstadoPlan.CERRADO: "cerrada sin terminar"}


class DialogoCarpeta(QDialog):
    def __init__(self, padre, carpetas: list[str]):
        super().__init__(padre)
        self.setWindowTitle(tr("Mover, renombrar o unir una carpeta"))
        self.setMinimumWidth(520)
        self.origen, self.destino = QComboBox(), QComboBox(editable=True)
        self.origen.addItems(carpetas)
        self.destino.addItems(carpetas)
        self.destino.setCurrentText("")
        formulario = QFormLayout()
        formulario.addRow(tr("Carpeta"), self.origen)
        formulario.addRow(tr("Pasa a ser"), self.destino)
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        botones.button(QDialogButtonBox.StandardButton.Ok).setText(tr("Preparar el plan"))
        botones.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("Cancelar"))
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        caja = QVBoxLayout(self)
        caja.addWidget(texto(tr("Elige una carpeta que ya exista para unirlas, o escribe una nueva para renombrarla o cambiarla "
                             "de sitio (por ejemplo 06_VIVIENDA/Luz). Todavía no se moverá nada.")))
        caja.addLayout(formulario)
        caja.addWidget(botones)


class PaginaReorganizacion(Pagina):
    def __init__(self, ventana):
        super().__init__(ventana, tr("Reorganización"),
                         tr("Prepara un plan para ordenar lo que ya está en la biblioteca. Primero ves qué pasaría; no se mueve "
                         "nada hasta que lo apruebas, y después se puede deshacer entero."))
        self.plan: list[Movimiento] = []
        self.ultima = None

        self.marco = QFrame()
        self.marco.setObjectName("tarjeta")
        interior = QVBoxLayout(self.marco)
        self.situacion = texto("")
        interior.addWidget(self.situacion)
        self.b_continuar = boton(tr("Continuar"), self._continuar, True)
        self.b_cerrar = boton(tr("Dejarlo como está"), self._cerrar)
        self.b_deshacer = boton(tr("Deshacer entera…"), self._deshacer)
        interior.addLayout(fila(self.b_continuar, self.b_cerrar, self.b_deshacer, None))
        self.caja.addWidget(self.marco)

        self.b_proponer = boton(tr("Proponer mejoras"), self._proponer, True)
        self.b_carpeta = boton(tr("Mover o unir una carpeta…"), self._carpeta)
        self.caja.addLayout(fila(self.b_proponer, self.b_carpeta, None))
        self.tabla = Tabla([tr("Documento"), tr("Carpeta actual"), tr("Carpeta nueva"), tr("Nombre nuevo"), tr("Comprobación")], 2)
        self.tabla.itemChanged.connect(self._marcado)
        self.tabla.itemSelectionChanged.connect(self._detalle)
        divisor, casilla, self.panel = con_vista(self.tabla, ventana, self._para_ver)
        self.caja.addWidget(divisor, 1)
        self.estado = texto(tr("Pulsa «Proponer mejoras» para revisar la biblioteca. No tiene coste: no usa la IA."))
        self.caja.addWidget(self.estado)
        self.vacias = QCheckBox(tr("Quitar las carpetas que queden vacías (nunca las principales)"))
        self.vacias.setChecked(True)
        self.caja.addLayout(fila(self.vacias, None, casilla))
        self.b_ejecutar = boton(tr("Ejecutar lo marcado…"), self._ejecutar, True)
        self.b_no = boton(tr("No volver a proponer"), self._descartar)
        self.b_todo = boton(tr("Marcar o desmarcar todo"), self._todo)
        self.b_previsto = boton(tr("Ver resultado previsto"), self._previsto)
        self.caja.addLayout(fila(self.b_todo, self.b_no, None, self.b_previsto, self.b_ejecutar))
        self._listar([])

    def refrescar(self) -> None:
        self.ultima = u = self.srv.reorganizador.ultimo()
        a_medias = bool(u) and u.estado == EstadoPlan.EN_CURSO
        self.marco.setVisible(bool(u))
        if u:
            self.situacion.setText(tr(t"Última reorganización ({fecha(u.creado)}): {tr(ESTADOS[u.estado])}, "
                                   t"{u.hechos} de {u.total} documentos movidos.")
                                   + (tr(" Decide qué hacer con ella antes de empezar otra.") if a_medias else ""))
        self.b_continuar.setVisible(a_medias)
        self.b_cerrar.setVisible(a_medias)
        self.b_deshacer.setVisible(bool(u) and u.estado != EstadoPlan.REVERTIDO and u.hechos + a_medias > 0)
        for b in (self.b_proponer, self.b_carpeta):
            b.setEnabled(not a_medias)
        self._contar()

    # --- plan -------------------------------------------------------------------------
    def _proponer(self) -> None:
        def fin(plan):
            self._listar(plan)
            if not plan:
                self.estado.setText(tr("La biblioteca está ordenada: no hay nada que proponer."))
        self.ventana.en_segundo_plano(lambda t: self.srv.reorganizador.proponer(t.progreso, t.cancelada), fin, cancelable=True)

    def _carpeta(self) -> None:
        dialogo = DialogoCarpeta(self, self.srv.biblioteca.carpetas())
        if dialogo.exec():
            origen, destino = dialogo.origen.currentText(), dialogo.destino.currentText().strip()
            self.ventana.en_segundo_plano(
                lambda t: self.srv.reorganizador.mover_carpeta(origen, destino, t.progreso, t.cancelada),
                self._listar, cancelable=True)

    def _listar(self, plan: list[Movimiento]) -> None:
        self.plan = plan
        self.tabla.blockSignals(True)
        self.tabla.llenar([(i, [m.nombre_actual, m.carpeta_actual, m.carpeta if m.carpeta != m.carpeta_actual else tr("(la misma)"),
                                m.nombre if m.nombre != m.nombre_actual else tr("(el mismo)"),
                                mensaje(m.problema or m.aviso) or tr("Correcto")]) for i, m in enumerate(plan)])
        for i, m in enumerate(plan):
            celda = self.tabla.item(i, 0)
            if m.problema:
                celda.setFlags(celda.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
                m.marcado = False
            celda.setCheckState(Qt.CheckState.Checked if m.marcado else Qt.CheckState.Unchecked)
        self.tabla.blockSignals(False)
        self._contar()

    def _para_ver(self) -> list:
        ids = self.tabla.elegidos()
        movimientos = [self.plan[ids[0]]] if len(ids) == 1 and ids[0] < len(self.plan) else []
        return [(m.nombre_actual, Path(self.srv.biblioteca.fisica(m.origen))) for m in movimientos]

    def _marcado(self, celda) -> None:
        if celda.column() == 0:
            m = self.plan[celda.row()]
            m.marcado = celda.checkState() == Qt.CheckState.Checked and not m.problema
            self._contar()

    def _contar(self) -> None:
        marcados = sum(m.marcado for m in self.plan)
        for b in (self.b_todo, self.b_no):
            b.setEnabled(bool(self.plan))
        for b in (self.b_ejecutar, self.b_previsto):
            b.setEnabled(marcados > 0)
        if self.plan:
            malos = sum(bool(m.problema) for m in self.plan)
            self.estado.setText(tr(t"{marcados} de {len(self.plan)} cambios marcados.")
                                + (tr(t" {malos} no se pueden hacer: mira la columna «Comprobación».") if malos else "")
                                + tr(" Selecciona una fila para ver el motivo.")
                                + (tr(" Los dudosos aparecen sin marcar: revísalos.") if marcados + malos < len(self.plan) else ""))

    def _detalle(self) -> None:
        elegidos = self.tabla.elegidos()
        if len(elegidos) == 1:
            m = self.plan[elegidos[0]]
            self.estado.setText(tr(t"De: {m.carpeta_actual}/{m.nombre_actual}\nA: {m.carpeta}/{m.nombre}\n{mensaje(m.motivo)}. "
                                t"{mensaje(m.problema or m.aviso)}"))
        else:
            self._contar()

    def _todo(self) -> None:
        validos = [m for m in self.plan if not m.problema]
        marcar = not all(m.marcado for m in validos)
        for m in validos:
            m.marcado = marcar
        self._listar(self.plan)

    def _descartar(self) -> None:
        elegidos = set(self.tabla.elegidos())
        if not elegidos:
            self.estado.setText(tr("Selecciona antes las filas que no quieres volver a ver."))
            return
        self.srv.reorganizador.descartar([self.plan[i] for i in elegidos])
        self._listar([m for i, m in enumerate(self.plan) if i not in elegidos])

    def _texto_previsto(self, maximo: int | None = None) -> str:
        cambios = self.srv.reorganizador.previsto(self.plan)
        lineas = [tr(t"{c}: {antes} → {despues} documentos") for c, antes, despues in cambios[:maximo]]
        if len(cambios) > len(lineas):
            lineas.append(tr(t"… y {len(cambios) - len(lineas)} carpetas más"))
        return "\n".join(lineas) or tr("Ninguna carpeta gana ni pierde documentos: solo cambian nombres.")

    def _previsto(self) -> None:
        dialogo = QDialog(self)
        dialogo.setWindowTitle(tr("Resultado previsto"))
        dialogo.resize(620, 420)
        caja = QVBoxLayout(dialogo)
        caja.addWidget(QPlainTextEdit(self._texto_previsto(), readOnly=True))
        caja.addLayout(fila(None, boton(tr("Cerrar"), dialogo.accept, True)))
        dialogo.exec()

    # --- ejecución --------------------------------------------------------------------
    def _ejecutar(self) -> None:
        """Se repite la simulación justo antes de pedir la aprobación: el disco ha podido cambiar."""
        def simulado(plan):
            self._listar(plan)
            cuantos = sum(m.marcado for m in plan)
            if cuantos and confirmar(
                    self, tr(t"Comprobación superada. Se van a cambiar {cuantos} documentos de carpeta o de nombre:\n\n"
                          t"{self._texto_previsto(12)}\n\nAntes se hará una copia de seguridad del índice y después se podrá "
                          t"deshacer todo. ¿Ejecutar?"), tr("Aprobar la reorganización")):
                quitar = self.vacias.isChecked()
                self._lanzar(lambda t: self.srv.reorganizador.ejecutar(plan, quitar, t.progreso, t.cancelada))
        # Solo se comprueba lo marcado; si se incluyera el resto, le reservaría nombres sin motivo.
        elegidos = [m for m in self.plan if m.marcado]
        self.ventana.en_segundo_plano(
            lambda t: self.srv.reorganizador.simular(elegidos, t.progreso, t.cancelada) and self.plan, simulado, cancelable=True)

    def _lanzar(self, funcion) -> None:
        def fin(r):
            self._listar([])
            self.refrescar()
            self.estado.setText(tr(t"Terminado y verificado: {len(r.correctas)} documentos en su nuevo sitio."))
            resumir(self, r, tr("Movidos y verificados"))

        def fallo(e):
            self._listar([])
            self.refrescar()
            self.ventana.mostrar_error(e)
        self.ventana.en_segundo_plano(funcion, fin, al_fallar=fallo, al_cancelar=lambda: (self._listar([]), self.refrescar()),
                                      cancelable=True)

    def _continuar(self) -> None:
        plan = self.ultima.id
        self._lanzar(lambda t: self.srv.reorganizador.continuar(plan, t.progreso, t.cancelada))

    def _cerrar(self) -> None:
        if confirmar(self, tr("Lo ya movido se queda en su sitio nuevo y el resto donde está. ¿Continuar?")):
            self.srv.reorganizador.cerrar(self.ultima.id)
            self.refrescar()

    def _deshacer(self) -> None:
        plan = self.ultima.id
        if confirmar(self, tr("Los documentos movidos volverán a la carpeta y al nombre que tenían. ¿Deshacer la reorganización?")):
            def fin(r):
                self._listar([])
                self.refrescar()
                if r.errores:
                    resumir(self, r, tr("Devueltos"))
                else:
                    informar(self, tr(t"Reorganización deshecha: {len(r.correctas)} documentos devueltos a su sitio."))
            self.ventana.en_segundo_plano(lambda t: self.srv.reorganizador.revertir(plan), fin)
