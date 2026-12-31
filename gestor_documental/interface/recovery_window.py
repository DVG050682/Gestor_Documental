from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QInputDialog, QTabWidget, QVBoxLayout, QWidget

from ..database.models import EstadoDoc, EstadoOp
from ..security.recovery_manager import Informe
from .common import Pagina, Tabla, avisar_error, boton, confirmar, fecha, fila, informar, resumir, tamano, texto


class PaginaRecuperacion(Pagina):
    def __init__(self, ventana):
        super().__init__(ventana, "Recuperación y papelera")
        self.informe: Informe | None = None
        pestanas = QTabWidget()
        self.caja.addWidget(pestanas)

        self.papelera = Tabla(["Nombre", "Ubicación anterior", "Tamaño", "Enviado"])
        self.papelera.setColumnWidth(1, 320)
        self.papelera.ordenable()
        self._pestana(pestanas, "Papelera", self.papelera, fila(
            boton("Eliminar definitivamente…", self._eliminar), None, boton("Restaurar", self._restaurar, True)))

        self.integridad = Tabla(["Archivo", "Situación"])
        self.integridad.setColumnWidth(1, 330)
        self.resumen = texto("Compara el índice con los archivos reales leyendo su contenido. No modifica nada.")
        self.ajustar = boton("Ajustar el índice…", self._ajustar)
        self.ajustar.setEnabled(False)
        self._pestana(pestanas, "Integridad", self.resumen, self.integridad,
                      fila(self.ajustar, None, boton("Comprobar integridad", self._comprobar, True)))

        self.dudosas = Tabla(["Origen", "Destino", "Resultado", "Fecha"])
        for columna in (1, 2):
            self.dudosas.setColumnWidth(columna, 300)
        self._pestana(pestanas, "Operaciones en revisión", texto(
            "Casos en los que el programa no pudo decidir con seguridad. No se ha borrado nada: revisa ambas "
            "rutas y, si hace falta, comprueba la integridad para actualizar el índice."), self.dudosas)

        self.copias = Tabla(["Copia", "Motivo", "Fecha", "Tamaño"])
        self._pestana(pestanas, "Copias de seguridad", texto(
            "Contienen índice, metadatos, historial y configuración; no los documentos."), self.copias, fila(
            boton("Restaurar esta copia…", self._restaurar_copia), None,
            boton("Crear copia ahora", self._crear_copia, True)))

    @staticmethod
    def _pestana(pestanas: QTabWidget, titulo: str, *elementos) -> None:
        pagina = QWidget()
        caja = QVBoxLayout(pagina)
        for e in elementos:
            caja.addWidget(e) if isinstance(e, QWidget) else caja.addLayout(e)
        pestanas.addTab(pagina, titulo)

    def refrescar(self) -> None:
        org = self.srv.organizador
        self.papelera.llenar([(d.id, [Path(d.ruta).name, d.ruta_previa or "Desconocida", tamano(d.tamano),
                                      fecha(d.actualizado)]) for d in org.listar(EstadoDoc.PAPELERA, limite=None)[0]])
        self.dudosas.llenar([(o.id, [o.origen, o.destino or "", o.resultado, fecha(o.creada)])
                             for o in org.operaciones(estado=EstadoOp.REVISION)])
        filas = []
        for c in self.srv.copias.listar():
            cuando, motivo = self.srv.copias.describir(c)
            filas.append((str(c), [c.name, motivo.replace("-", " ").capitalize(), f"{cuando:%d/%m/%Y %H:%M}",
                                   tamano(c.stat().st_size)]))
        self.copias.llenar(filas)

    # --- papelera ---------------------------------------------------------------------
    def _restaurar(self) -> None:
        ids = self.papelera.elegidos()
        if ids:
            def fin(r):
                self.refrescar()
                resumir(self, r, "Restaurados")
            self.ventana.en_segundo_plano(lambda t: self.srv.organizador.restaurar(ids, t.progreso), fin)

    def _eliminar(self) -> None:
        ids = self.papelera.elegidos()
        if not ids:
            return
        palabra, ok = QInputDialog.getText(
            self, "Eliminación definitiva",
            f"Vas a borrar {len(ids)} documento(s) del disco. El programa NO podrá recuperarlos\n"
            "y las copias de seguridad no contienen documentos.\n\nEscribe ELIMINAR para continuar:")
        if ok:
            def tarea(t):
                for doc_id in ids:
                    self.srv.tx.eliminar(doc_id, palabra.strip())
            self.ventana.en_segundo_plano(tarea, lambda _: self.refrescar(), al_fallar=self._fallo)

    def _fallo(self, e) -> None:
        self.refrescar()
        avisar_error(self, e)

    # --- integridad -------------------------------------------------------------------
    def _comprobar(self) -> None:
        self.ventana.en_segundo_plano(lambda t: self.srv.recuperacion.revisar(t.progreso, t.cancelada),
                                      self._mostrar_informe, cancelable=True)

    def _mostrar_informe(self, i: Informe) -> None:
        self.informe = i
        filas = ([(None, [r, "Falta: no está en el disco"]) for _, r in i.faltantes]
                 + [(None, [r, "Contenido distinto del registrado"]) for _, r, _, _ in i.modificados]
                 + [(None, [r, f"Movido fuera del programa (antes {a})"]) for _, a, r, _, _ in i.reubicados]
                 + [(None, [r, "Sin registrar en el índice"]) for r, _, _ in i.no_registrados]
                 + [(None, [r, "Vuelve a estar en el disco"]) for _, r in i.reaparecidos]
                 + [(None, [r, "No se puede leer"]) for r in i.ilegibles])
        self.integridad.llenar(filas)
        self.resumen.setText(f"{i.comprobados} archivos comprobados. "
                             + ("Todo correcto." if i.correcto else f"{len(filas)} diferencias."))
        self.ajustar.setEnabled(not i.correcto)

    def _ajustar(self) -> None:
        i = self.informe
        if not confirmar(self, f"Se añadirán al índice {len(i.no_registrados)} archivos y se actualizará la ruta "
                               f"de {len(i.reubicados)}. {len(i.faltantes)} quedarán marcados como ausentes.\n\nNo se moverá ni borrará ningún archivo. ¿Continuar?"):
            return
        aceptar = bool(i.modificados) and confirmar(
            self, f"{len(i.modificados)} archivos tienen un contenido distinto del registrado.\n\nSi los has editado "
                  "tú, acepta el cambio. Si no, responde No y revísalos: podrían estar dañados.\n\n"
                  "¿Aceptar su contenido actual?")

        def fin(n):
            self.ajustar.setEnabled(False)
            self.refrescar()
            self.resumen.setText(f"Índice ajustado: {n} cambios. Vuelve a comprobar para confirmarlo.")
        self.ventana.en_segundo_plano(lambda t: self.srv.recuperacion.reconstruir_indice(i, aceptar), fin)

    # --- copias -----------------------------------------------------------------------
    def _crear_copia(self) -> None:
        def fin(_):
            self.refrescar()
            informar(self, self.srv.copias.aviso or "Copia creada y verificada.")
        self.ventana.en_segundo_plano(lambda t: self.srv.copias.crear(), fin)

    def _restaurar_copia(self) -> None:
        for copia in self.copias.elegidos()[:1]:
            if confirmar(self, "El índice y el historial volverán al momento de esa copia. Tus documentos no se "
                               "tocan.\n\nAntes se guardará una copia del estado actual. ¿Continuar?"):
                def fin(_):
                    self.refrescar()
                    informar(self, "Copia restaurada. Comprueba ahora la integridad para detectar los "
                                   "cambios posteriores a esa copia.")
                self.ventana.en_segundo_plano(lambda t: self.srv.copias.restaurar(Path(copia)), fin)
