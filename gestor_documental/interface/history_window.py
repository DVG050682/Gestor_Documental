from __future__ import annotations

from ..database.models import EstadoOp, TipoOp
from .common import Pagina, Tabla, boton, confirmar, fecha, fila, resumir, rotulo, texto


class PaginaHistorial(Pagina):
    def __init__(self, ventana):
        super().__init__(ventana, "Historial de operaciones",
                         "Todo lo que el programa ha hecho con tus archivos (últimas 500 operaciones).")
        self.tabla = Tabla(["Nº", "Fecha", "Operación", "Estado", "Lote", "Origen", "Destino", "Motivo", "Resultado"], 6)
        for columna, ancho in ((0, 50), (4, 50), (5, 220)):
            self.tabla.setColumnWidth(columna, ancho)
        self.tabla.itemSelectionChanged.connect(self._detalle)
        self.detalle = texto("Selecciona una operación para ver todos sus datos.")
        self.detalle.setTextInteractionFlags(self.detalle.textInteractionFlags().TextSelectableByMouse)
        self.caja.addWidget(self.tabla)
        self.caja.addWidget(self.detalle)
        self.caja.addLayout(fila(boton("Actualizar", self.refrescar), None,
                                 boton("Deshacer todo el lote", self._deshacer_lote),
                                 boton("Deshacer operación", self._deshacer, True)))

    def refrescar(self) -> None:
        self.ops = {o.id: o for o in self.srv.organizador.operaciones()}
        self.tabla.llenar([(o.id, [str(o.id), fecha(o.creada), rotulo(o.tipo), rotulo(o.estado),
                                   str(o.lote_id or ""), o.origen, o.destino or "", o.motivo, o.resultado])
                           for o in self.ops.values()])

    def _elegida(self):
        ids = self.tabla.elegidos()
        return self.ops.get(ids[0]) if len(ids) == 1 else None

    def _detalle(self) -> None:
        o = self._elegida()
        if o:
            self.detalle.setText(f"Operación {o.id} ({o.actor}) · {o.motivo}\nResultado: {o.resultado}\n"
                                 f"De: {o.origen}\nA: {o.destino or '—'}\nSHA-256: {o.sha256 or '—'}")

    def _deshacer(self) -> None:
        o = self._elegida()
        if o is None or o.estado != EstadoOp.COMPLETADA or o.tipo not in TipoOp.REVERSIBLES:
            self.detalle.setText("Selecciona una única operación completada de incorporación, copia, movimiento, "
                                 "papelera o restauración.")
            return
        if not confirmar(self, f"¿Deshacer la operación {o.id}?\n\nEl archivo volverá a:\n"
                               f"{o.origen if o.tipo != TipoOp.COPIA else 'la papelera (el original no se movió)'}"):
            return

        def fallo(e):
            if "se ha modificado después" in str(e) and confirmar(
                    self, f"{e}\n\n¿Deshacer de todos modos conservando la versión modificada?"):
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
            self.detalle.setText("Selecciona una operación que pertenezca a un lote.")
            return
        if confirmar(self, f"¿Deshacer todas las operaciones del lote {o.lote_id}?"):
            def fin(r):
                self.refrescar()
                resumir(self, r, "Deshechas")
            self.ventana.en_segundo_plano(lambda t: self.srv.recuperacion.deshacer_lote(o.lote_id), fin)
