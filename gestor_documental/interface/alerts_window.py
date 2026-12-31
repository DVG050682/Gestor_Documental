from __future__ import annotations

from datetime import date
from pathlib import Path

from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLineEdit, QVBoxLayout, QWidget

from ..alerts.alert_manager import IA, USUARIO, Aviso, leer_antelacion
from ..database.models import EstadoAlerta
from ..errors import ErrorGestor
from .common import (Pagina, Tabla, abrir_documento, avisar_error, boton, confirmar, cuantos, dia, fila, informar, texto, Valor)
from .inbox_window import texto_a_fecha
from .preview import con_vista

ESTADOS = {EstadoAlerta.PENDIENTE: "Por confirmar", EstadoAlerta.CONFIRMADA: "Confirmada", EstadoAlerta.RESUELTA: "Resuelta",
           EstadoAlerta.CANCELADA: "Cancelada"}
CONCEPTOS = ["Caducidad de DNI", "Caducidad de pasaporte", "Caducidad de permiso de conducir", "Renovación de seguro", "ITV",
             "Fin de contrato", "Fin de garantía", "Revisión periódica", "Plazo administrativo"]
REPETIR = (("No se repite", 0), ("Cada mes", 1), ("Cada 3 meses", 3), ("Cada 6 meses", 6), ("Cada año", 12), ("Cada 2 años", 24),
           ("Cada 4 años", 48), ("Cada 5 años", 60), ("Cada 10 años", 120))


def plazo(a: Aviso) -> str:
    n = a.dias()
    return Valor(("Venció " if n < 0 else "") + a.cuando() if n < 0 else a.cuando().capitalize(), n)


class DialogoAlerta(QDialog):
    """Escribir o corregir un vencimiento. Lo que se guarda aquí queda confirmado."""

    def __init__(self, padre, srv, aviso: Aviso | None = None, ficha=None, concepto: str = ""):
        super().__init__(padre)
        self.srv, self.aviso, self.ficha = srv, aviso, ficha or (aviso.ficha if aviso else None)
        self.setWindowTitle("Editar vencimiento" if aviso else "Nuevo vencimiento")
        self.setMinimumWidth(560)
        caja, formulario = QVBoxLayout(self), QFormLayout()
        if self.ficha:
            caja.addWidget(texto(self.ficha.nombre, "subtitulo"))
            caja.addLayout(fila(boton("Abrir el documento", self._abrir), None))
        if aviso and aviso.motivo:
            caja.addWidget(texto(aviso.motivo, "ayuda" if aviso.segura else "aviso"))
        self.fecha = QLineEdit(f"{aviso.fecha:%d/%m/%Y}" if aviso else "", placeholderText="DD/MM/AAAA")
        self.concepto, self.persona, self.repetir = QComboBox(editable=True), QComboBox(editable=True), QComboBox()
        self.concepto.addItems(CONCEPTOS)
        self.concepto.setCurrentText(aviso.concepto if aviso else concepto)
        self.persona.addItems(["", *(n for _, n in srv.buscador.nombres())])
        titulares = ", ".join(n for _, n, rol in self.ficha.personas if rol == "titular") if self.ficha else ""
        self.persona.setCurrentText(aviso.persona if aviso else titulares)
        for rotulo, meses in REPETIR:
            self.repetir.addItem(rotulo, meses)
        if aviso and self.repetir.findData(aviso.repetir_meses) < 0:
            self.repetir.addItem(f"Cada {aviso.repetir_meses} meses", aviso.repetir_meses)
        self.repetir.setCurrentIndex(self.repetir.findData(aviso.repetir_meses if aviso else 0))
        general = ", ".join(map(str, srv.config.avisos_antelacion))
        self.antelacion = QLineEdit(", ".join(map(str, aviso.antelacion)) if aviso and aviso.propia else "",
                                    placeholderText=f"{general} (lo general)")
        self.antelacion.setToolTip("Días antes de la fecha, separados por comas. 0 es el mismo día. Vacío: lo de Configuración.")
        self.notas = QLineEdit(aviso.notas if aviso else "")
        for rotulo, campo in (("Fecha", self.fecha), ("Qué vence", self.concepto), ("Persona", self.persona),
                              ("Avisar con (días)", self.antelacion), ("Se repite", self.repetir), ("Notas", self.notas)):
            formulario.addRow(rotulo, campo)
        caja.addLayout(formulario)
        botones = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        botones.button(QDialogButtonBox.StandardButton.Save).setText("Guardar y confirmar")
        botones.button(QDialogButtonBox.StandardButton.Cancel).setText("Volver")
        botones.accepted.connect(self.accept)
        botones.rejected.connect(self.reject)
        caja.addWidget(botones)

    def _abrir(self) -> None:
        abrir_documento(self, Path(self.srv.biblioteca.fisica(self.ficha.doc.ruta)))

    def accept(self) -> None:
        try:
            try:
                cuando = date.fromisoformat(texto_a_fecha(self.fecha.text()) or "")
            except ValueError:
                raise ErrorGestor("Escribe la fecha como DD/MM/AAAA.") from None
            propia = self.antelacion.text().strip()
            self.srv.alertas.guardar(
                self.aviso.id if self.aviso else None, fecha=cuando, concepto=self.concepto.currentText(),
                persona=self.persona.currentText(), documento_id=self.ficha.id if self.ficha else None,
                antelacion=leer_antelacion(propia) if propia else None, repetir_meses=self.repetir.currentData(),
                notas=self.notas.text())
        except Exception as e:
            return avisar_error(self, e)  # la ventana sigue abierta con lo escrito
        super().accept()


class PaginaAlertas(Pagina):
    def __init__(self, ventana):
        super().__init__(ventana, "Alertas y vencimientos",
                         "El programa propone fechas; solo avisa de las que tú confirmas. Compruébalas en el documento, a la derecha.")
        self.alertas: dict[int, Aviso] = {}
        self.sin_fecha: list = []
        self.ver = QComboBox()
        for rotulo, estados in (("Activas", EstadoAlerta.ACTIVAS), ("Por confirmar", (EstadoAlerta.PENDIENTE,)),
                                ("Confirmadas", (EstadoAlerta.CONFIRMADA,)), ("Resueltas", (EstadoAlerta.RESUELTA,)),
                                ("Canceladas", (EstadoAlerta.CANCELADA,))):
            self.ver.addItem(rotulo, estados)
        self.ver.currentIndexChanged.connect(lambda: self._listar())
        self.caja.addLayout(fila(boton("Buscar vencimientos", self._buscar, True), boton("Buscar con IA…", self._buscar_ia),
                                 boton("Nueva…", self._nueva), None, texto("Mostrar"), self.ver))
        self.falta = texto("", "aviso")
        self.poner = boton("Poner su fecha…", self._poner)
        self.banda = QWidget()
        banda = fila(self.falta, self.poner)
        banda.setContentsMargins(0, 0, 0, 0)
        banda.setStretch(0, 1)
        self.banda.setLayout(banda)
        self.banda.hide()
        self.caja.addWidget(self.banda)
        self.tabla = Tabla(["Fecha", "Faltan", "Qué vence", "Persona", "Estado", "Fiabilidad", "Documento"], 6)
        self.tabla.ordenable()
        self.tabla.itemSelectionChanged.connect(self._detalle)
        self.tabla.doubleClicked.connect(lambda: self._editar())
        divisor, casilla, self.panel = con_vista(self.tabla, ventana, self._para_ver)
        self.caja.addWidget(divisor, 1)
        self.estado = texto("")
        pie = fila(self.estado, casilla)
        pie.setStretch(0, 1)
        self.caja.addLayout(pie)
        self.caja.addLayout(fila(
            boton("Abrir", self._abrir), boton("Editar…", self._editar), None,
            boton("Devolver a pendiente", lambda: self._hacer(self.srv.alertas.reabrir)),
            boton("Cancelar alerta", lambda: self._hacer(self.srv.alertas.cancelar)),
            boton("Resuelta", self._resolver), boton("Confirmar", self._confirmar, True)))

    def refrescar(self) -> None:
        self._listar()
        # Mirar lo ya leído es gratis y rápido; leer documentos nuevos se deja para el botón.
        self.ventana.en_segundo_plano(lambda t: (self.srv.alertas.detectar(cancelado=t.cancelada), self.srv.alertas.identidad_sin_fecha()),
                                      self._detectadas, silenciosa=True)

    def _detectadas(self, resultado) -> None:
        nuevas, self.sin_fecha = resultado
        if nuevas:
            self._listar()
        if self.sin_fecha:
            nombres = ", ".join(f.nombre for f in self.sin_fecha[:3])
            resto = f" y {len(self.sin_fecha) - 3} más" if len(self.sin_fecha) > 3 else ""
            self.falta.setText(f"No se ha podido leer la caducidad de: {nombres}{resto}.")
        self.banda.setVisible(bool(self.sin_fecha))

    def _listar(self) -> None:
        self.alertas = {a.id: a for a in self.srv.alertas.listar(self.ver.currentData())}
        self.tabla.llenar([(a.id, [dia(a.fecha), plazo(a), a.concepto, a.persona, ESTADOS[a.estado],
                                   "Escrita por ti" if a.origen == USUARIO else "Clara" if a.segura else "Necesita revisión",
                                   a.ficha.nombre if a.ficha else ""])
                           for a in self.alertas.values()])
        self._contar()

    def _contar(self) -> None:
        pendientes = sum(a.estado == EstadoAlerta.PENDIENTE for a in self.alertas.values())
        self.estado.setText(cuantos(len(self.alertas), "vencimiento", "vencimientos")
                            + (f", {pendientes} por confirmar." if pendientes else ".") if self.alertas else
                            "No hay nada que mostrar. «Buscar vencimientos» lee tus documentos en este equipo, sin coste.")

    def _para_ver(self) -> list:
        ids = self.tabla.elegidos()
        f = self.alertas[ids[0]].ficha if len(ids) == 1 and ids[0] in self.alertas else None
        return [(f.nombre, Path(self.srv.biblioteca.fisica(f.doc.ruta)))] if f else []

    def _detalle(self) -> None:
        ids = self.tabla.elegidos()
        if len(ids) != 1:
            return self._contar()
        a = self.alertas[ids[0]]
        partes = ["" if a.segura else "NECESITA REVISIÓN. ", a.motivo, " Lo propone la IA." if a.origen == IA else "",
                  f"\nNotas: {a.notas}" if a.notas else "",
                  f"\nAvisos: {', '.join('el mismo día' if d == 0 else f'{d} días antes' for d in a.antelacion)}."
                  if a.estado == EstadoAlerta.CONFIRMADA else ""]
        self.estado.setText("".join(partes))

    def _elegidas(self) -> list[Aviso]:
        elegidas = [self.alertas[i] for i in self.tabla.elegidos()]
        if not elegidas:
            self.estado.setText("Selecciona antes una fila.")
        return elegidas

    # --- buscar -----------------------------------------------------------------------
    def _encontradas(self, nuevas: int, problemas: list[str]) -> None:
        self.ver.setCurrentIndex(0)
        self.refrescar()
        mensaje = (cuantos(nuevas, "fecha nueva", "fechas nuevas") + " por confirmar." if nuevas
                   else "No se han encontrado fechas nuevas.")
        if problemas:
            mensaje += f"\n\n{cuantos(len(problemas), 'documento', 'documentos')} con problemas:\n" + "\n".join(f"• {p}" for p in problemas[:8])
        informar(self, mensaje)

    def _buscar(self) -> None:
        def tarea(t):
            _, problemas = self.srv.buscador.leer_pendientes(t.progreso, t.cancelada)
            return self.srv.alertas.detectar(t.progreso, t.cancelada), problemas
        self.ventana.en_segundo_plano(tarea, lambda r: self._encontradas(*r), al_cancelar=self.refrescar, cancelable=True)

    def _buscar_ia(self) -> None:
        def preguntar(previsto):
            nombres, fuera, coste = previsto
            quedan = f"{fuera} quedan fuera porque los has excluido de la IA.\n" if fuera else ""
            if not nombres:
                return informar(self, f"No hay documentos nuevos que enviar a la IA.\n{quedan}")
            lista = "\n".join(f"• {n}" for n in nombres[:12]) + (f"\n… y {len(nombres) - 12} más" if len(nombres) > 12 else "")
            if confirmar(self, f"Se enviará a la IA el TEXTO de {cuantos(len(nombres), 'documento', 'documentos')}:\n\n{lista}\n\n{quedan}"
                               f"Coste máximo aproximado: {coste:.3f} USD.\n\nLo que encuentre quedará por confirmar. ¿Continuar?",
                         "Buscar vencimientos con IA"):
                self.ventana.en_segundo_plano(lambda t: self.srv.alertas.buscar_ia(t.progreso, t.cancelada),
                                              lambda r: self._encontradas(*r), al_cancelar=self.refrescar, cancelable=True)

        def preparar(t):
            self.srv.ia.comprobar_activa()
            self.srv.buscador.leer_pendientes(t.progreso, t.cancelada)
            self.srv.alertas.detectar(t.progreso, t.cancelada)
            return self.srv.alertas.previsto_ia()
        self.ventana.en_segundo_plano(preparar, preguntar, al_cancelar=self.refrescar, cancelable=True)

    # --- decidir ----------------------------------------------------------------------
    def _hacer(self, accion) -> None:
        if (elegidas := self._elegidas()):
            try:
                accion([a.id for a in elegidas])
            except Exception as e:
                avisar_error(self, e)
            self._listar()

    def _confirmar(self) -> None:
        dudosas = [a for a in self._elegidas() if not a.segura]
        if dudosas:
            lista = "\n".join(f"• {a.fecha:%d/%m/%Y} · {a.concepto}{f' · {a.ficha.nombre}' if a.ficha else ''}" for a in dudosas[:10])
            if not confirmar(self, f"Estas fechas no son seguras:\n\n{lista}\n\n¿Las has comprobado en el documento?", "Fechas por revisar"):
                return
        if self.tabla.elegidos():
            self._hacer(self.srv.alertas.confirmar)

    def _resolver(self) -> None:
        siguientes = []
        self._hacer(lambda ids: siguientes.extend(self.srv.alertas.resolver(ids)))
        if siguientes:
            self.estado.setText("Creada la siguiente: " + ", ".join(f"{f:%d/%m/%Y}" for f in siguientes))

    def _editar(self) -> None:
        elegidas = self._elegidas()
        if len(elegidas) == 1:
            if DialogoAlerta(self, self.srv, elegidas[0]).exec():
                self._listar()
        elif elegidas:
            self.estado.setText("Selecciona una sola fila para editarla.")

    def _nueva(self) -> None:
        if DialogoAlerta(self, self.srv).exec():
            self._listar()

    def _poner(self) -> None:
        f = self.sin_fecha[0]
        if DialogoAlerta(self, self.srv, ficha=f, concepto=f"Caducidad de {f.doc.tipo_documental}").exec():
            self.refrescar()

    def _abrir(self) -> None:
        for a in self._elegidas()[:1]:
            if a.ficha:
                abrir_documento(self, Path(self.srv.biblioteca.fisica(a.ficha.doc.ruta)))
            else:
                self.estado.setText("Esta alerta no está unida a ningún documento.")
