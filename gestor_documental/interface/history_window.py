from __future__ import annotations

from ..database.models import EstadoOp, TipoOp
from ..i18n import mensaje, tr
from .common import Pagina, Tabla, boton, confirmar, fecha, fila, resumir, rotulo, texto


class PaginaHistorial(Pagina):
    def __init__(self, ventana):
        super().__init__(ventana, tr("Historial de operaciones"),
                         tr("Todo lo que el programa ha hecho con tus archivos (últimas 500 operaciones)."))
        self.tabla = Tabla(["Nº", tr("Fecha"), tr("Operación"), tr("Estado"), tr("Lote"), tr("Origen"), tr("Destino"), tr("Motivo"), tr("Resultado")], 6)
        self.tabla.itemSelectionChanged.connect(self._detalle)
        self.detalle = texto(tr("Selecciona una operación para ver todos sus datos."))
        self.detalle.setTextInteractionFlags(self.detalle.textInteractionFlags().TextSelectableByMouse)
        self.caja.addWidget(self.tabla)
        self.caja.addWidget(self.detalle)
        self.caja.addLayout(fila(boton(tr("Actualizar"), self.refrescar), None,
                                 boton(tr("Deshacer todo el lote"), self._deshacer_lote),
                                 boton(tr("Deshacer operación"), self._deshacer, True)))

    def refrescar(self) -> None:
        self.ops = {o.id: o for o in self.srv.organizador.operaciones()}
        self.tabla.llenar([(o.id, [str(o.id), fecha(o.creada), rotulo(o.tipo), rotulo(o.estado),
                                   str(o.lote_id or ""), o.origen, o.destino or "", mensaje(o.motivo), mensaje(o.resultado)])
                           for o in self.ops.values()])

    def _elegida(self):
        ids = self.tabla.elegidos()
        return self.ops.get(ids[0]) if len(ids) == 1 else None

    def _detalle(self) -> None:
        o = self._elegida()
        if o:
            self.detalle.setText(tr(t"Operación {o.id} ({tr(o.actor)}) · {mensaje(o.motivo)}\nResultado: {mensaje(o.resultado)}\n"
                                 t"De: {o.origen}\nA: {o.destino or '—'}\nSHA-256: {o.sha256 or '—'}"))

    def _deshacer(self) -> None:
        o = self._elegida()
        if o is None or o.estado != EstadoOp.COMPLETADA or o.tipo not in TipoOp.REVERSIBLES:
            self.detalle.setText(tr("Selecciona una única operación completada de incorporación, copia, movimiento, "
                                 "papelera o restauración."))
            return
        if not confirmar(self, tr(t"¿Deshacer la operación {o.id}?\n\nEl archivo volverá a:\n"
                               t"{o.origen if o.tipo != TipoOp.COPIA else tr('la papelera (el original no se movió)')}")):
            return

        def fallo(e):
            if "se ha modificado después" in str(e) and confirmar(
                    self, tr(t"{mensaje(e)}\n\n¿Deshacer de todos modos conservando la versión modificada?")):
                self._lanzar(o.id, True)
            elif "se ha modificado después" not in str(e):
                self.ventana.mostrar_error(e)
        self._lanzar(o.id, False, fallo)

    def _lanzar(self, op_id: int, aceptar: bool, fallo=None) -> None:
        self.ventana.en_segundo_plano(
            lambda t: self.srv.recuperacion.deshacer(op_id, aceptar_modificado=aceptar),
            lambda _: self.refrescar(), al_fallar=fallo)

    def _deshacer_lote(self) -> None:
        o = self._elegida()
        if o is None or not o.lote_id:
            self.detalle.setText(tr("Selecciona una operación que pertenezca a un lote."))
            return
        if confirmar(self, tr(t"¿Deshacer todas las operaciones del lote {o.lote_id}?")):
            def fin(r):
                self.refrescar()
                resumir(self, r, tr("Deshechas"))
            self.ventana.en_segundo_plano(lambda t: self.srv.recuperacion.deshacer_lote(o.lote_id), fin)
