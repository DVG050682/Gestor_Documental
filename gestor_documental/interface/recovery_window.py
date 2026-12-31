from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QInputDialog, QSpinBox, QTabWidget, QVBoxLayout, QWidget

from ..database.models import EstadoDoc, EstadoOp
from ..security.recovery_manager import Informe
from .common import Pagina, Tabla, avisar_error, boton, confirmar, cuantos, fecha, fila, informar, resumir, tamano, texto
from .preview import con_vista


class PaginaRecuperacion(Pagina):
    def __init__(self, ventana):
        super().__init__(ventana, "Recuperación y papelera")
        self.informe: Informe | None = None
        pestanas = QTabWidget()
        self.caja.addWidget(pestanas)

        self.papelera = Tabla(["Nombre", "Ubicación anterior", "Tamaño", "Enviado"])
        self.papelera.ordenable()
        divisor, casilla, self.panel = con_vista(self.papelera, ventana, self._para_ver)
        self._pestana(pestanas, "Papelera", divisor, fila(
            boton("Eliminar definitivamente…", self._eliminar), casilla, None, boton("Restaurar", self._restaurar, True)))

        self.integridad = Tabla(["Archivo", "Situación"])
        self.resumen = texto("Compara el índice con los archivos reales leyendo su contenido. No modifica nada.")
        self.ajustar = boton("Ajustar el índice…", self._ajustar)
        self.ajustar.setEnabled(False)
        self._pestana(pestanas, "Integridad", self.resumen, self.integridad,
                      fila(self.ajustar, None, boton("Comprobar integridad", self._comprobar, True)))

        self.dudosas = Tabla(["Origen", "Destino", "Resultado", "Fecha"])
        self._pestana(pestanas, "Operaciones en revisión", texto(
            "Casos en los que el programa no pudo decidir con seguridad. No se ha borrado nada: revisa ambas "
            "rutas y, si hace falta, comprueba la integridad para actualizar el índice."), self.dudosas)

        self.copias = Tabla(["Copia", "Motivo", "Fecha", "Tamaño"])
        self._pestana(pestanas, "Copias del índice", texto(
            "Contienen índice, metadatos, historial y configuración; no los documentos."), self.copias, fila(
            boton("Restaurar esta copia…", self._restaurar_copia), boton("Restaurar desde un archivo…", self._restaurar_archivo), None,
            boton("Crear copia ahora", self._crear_copia, True)))

        self.situacion = texto("")
        self.cada = QSpinBox(minimum=0, maximum=365, suffix=" días", specialValueText="Solo cuando yo lo pida")
        self.cada.editingFinished.connect(self._fijar_cada)
        self.fallos = Tabla(["Archivo y problema"], 0)
        donde, cuando = fila(self.situacion, boton("Elegir carpeta…", self._elegir_destino)), texto("Copiar sola al abrir el programa, cada")
        donde.setStretch(0, 1)
        cuando.setWordWrap(False)
        self._pestana(pestanas, "Copia de los documentos", texto(
            "Guarda en otra carpeta, mejor en un disco externo, todos los documentos de la biblioteca como archivos normales, y una copia del "
            "índice. Solo se copia lo nuevo. Lo que quites de la biblioteca no se borra de la copia: pasa a su carpeta «Retirados»."),
            donde, fila(cuando, self.cada, None), self.fallos,
            fila(boton("Comprobar la copia", self._comprobar_copia), boton("Recuperar los que faltan…", self._recuperar), None,
                 boton("Copiar ahora", self._copiar_documentos, True)))

    @staticmethod
    def _pestana(pestanas: QTabWidget, titulo: str, *elementos) -> None:
        pagina = QWidget()
        caja = QVBoxLayout(pagina)
        for e in elementos:
            caja.addWidget(e) if isinstance(e, QWidget) else caja.addLayout(e)
        pestanas.addTab(pagina, titulo)

    def refrescar(self) -> None:
        org = self.srv.organizador
        retirados = org.listar(EstadoDoc.PAPELERA, limite=None)[0]
        self._rutas = {d.id: Path(self.srv.biblioteca.fisica(d.ruta)) for d in retirados}
        self.papelera.llenar([(d.id, [Path(d.ruta).name, d.ruta_previa or "Desconocida", tamano(d.tamano),
                                      fecha(d.actualizado)]) for d in retirados])
        self.dudosas.llenar([(o.id, [o.origen, o.destino or "", o.resultado, fecha(o.creada)])
                             for o in org.operaciones(estado=EstadoOp.REVISION)])
        filas = []
        for c in self.srv.copias.listar():
            cuando, motivo = self.srv.copias.describir(c)
            filas.append((str(c), [c.name, motivo.replace("-", " ").capitalize(), f"{cuando:%d/%m/%Y %H:%M}",
                                   tamano(c.stat().st_size)]))
        self.copias.llenar(filas)
        self._ver_situacion()

    def _para_ver(self) -> list:
        ids = self.papelera.elegidos()
        return [(self._rutas[ids[0]].name, self._rutas[ids[0]])] if len(ids) == 1 else []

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
            "y solo quedarán en la copia de los documentos, si la has hecho.\n\nEscribe ELIMINAR para continuar:")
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
            self._restaurar_ruta(Path(copia))

    def _restaurar_ruta(self, copia: Path) -> None:
        if confirmar(self, "El índice y el historial volverán al momento de esa copia. Tus documentos no se "
                           "tocan.\n\nAntes se guardará una copia del estado actual. ¿Continuar?"):
            def fin(_):
                self.refrescar()
                informar(self, "Copia restaurada. Comprueba ahora la integridad para detectar los "
                               "cambios posteriores a esa copia.")
            self.ventana.en_segundo_plano(lambda t: self.srv.copias.restaurar(copia), fin)

    def _restaurar_archivo(self) -> None:
        archivo, _ = QFileDialog.getOpenFileName(self, "Copia del índice", "", "Copias (*.zip)")
        if archivo:
            self._restaurar_ruta(Path(archivo))

    # --- copia de los documentos ------------------------------------------------------
    def _ver_situacion(self) -> None:
        copia = self.srv.copia_documentos
        self.cada.setValue(self.srv.config.dias_entre_copias_documentos)
        if not copia.raiz:
            frase = "Todavía no has elegido dónde guardarla. Hasta entonces, tus documentos solo están en la biblioteca."
        elif not copia.disponible():
            frase = f"No se encuentra {copia.raiz.parent}. ¿Está conectado el disco?"
        else:
            ultima = copia.ultima()
            frase = f"En {copia.raiz}\n" + (f"Última copia completa: {ultima:%d/%m/%Y %H:%M}" if ultima else "Aún no hay una copia completa.")
        self.situacion.setText(frase)

    def _fijar_cada(self) -> None:
        if self.srv.config.dias_entre_copias_documentos != self.cada.value():
            self.srv.config.dias_entre_copias_documentos = self.cada.value()
            try:
                self.srv.config.guardar()
            except OSError as e:
                avisar_error(self, e)

    def _elegir_destino(self) -> None:
        carpeta = QFileDialog.getExistingDirectory(self, "Dónde guardar la copia de los documentos")
        if carpeta:
            try:
                self.srv.copia_documentos.elegir(Path(carpeta))
                if Path(carpeta).resolve().drive.lower() == self.srv.biblioteca.raiz.resolve().drive.lower():
                    informar(self, "Esa carpeta está en el mismo disco que la biblioteca. Sirve contra borrados, pero no si el disco se estropea.")
            except Exception as e:
                avisar_error(self, e)
            self._ver_situacion()

    def _copiar_documentos(self) -> None:
        def fin(r):
            self._ver_situacion()
            self.fallos.llenar([(None, [p]) for p in r.problemas])
            informar(self, f"Copiados y comprobados: {r.copiados}. Sin cambios: {r.sin_cambios}. Cambiados de sitio: {r.recolocados}. "
                           f"Apartados en «Retirados»: {r.retirados}."
                           + (f"\n\n{cuantos(len(r.problemas), 'archivo no se ha podido copiar', 'archivos no se han podido copiar')}; "
                              "están en la lista." if r.problemas else ""))
        self.ventana.en_segundo_plano(lambda t: self.srv.copia_documentos.copiar(t.progreso, t.cancelada), fin,
                                      al_cancelar=self._ver_situacion, cancelable=True)

    def _comprobar_copia(self) -> None:
        def fin(resultado):
            bien, mal = resultado
            self.fallos.llenar([(None, [p]) for p in mal])
            informar(self, f"{cuantos(bien, 'documento correcto', 'documentos correctos')} en la copia."
                           + (f" {len(mal)} con problemas: pulsa «Copiar ahora» para volver a copiarlos." if mal else ""))

        def tarea(t):
            return self.srv.copia_documentos.comprobar(t.progreso, t.cancelada)
        self.ventana.en_segundo_plano(tarea, fin, cancelable=True)

    def _recuperar(self) -> None:
        def preguntar(lista):
            if not lista:
                return informar(self, "No falta en la biblioteca ningún documento que esté en la copia.")
            nombres = "\n".join(f"• {Path(r).name}" for _, r, _ in lista[:12]) + (f"\n… y {len(lista) - 12} más" if len(lista) > 12 else "")
            if confirmar(self, f"Faltan en la biblioteca y están en la copia:\n\n{nombres}\n\n¿Volver a ponerlos en su sitio? No se sustituye "
                               "ningún archivo."):
                def fin(resultado):
                    hechos, problemas = resultado
                    self.refrescar()
                    self.fallos.llenar([(None, [p]) for p in problemas])
                    informar(self, f"Recuperados: {hechos}." + (f" Con problemas: {len(problemas)}." if problemas else ""))
                self.ventana.en_segundo_plano(lambda t: self.srv.copia_documentos.recuperar(lista, t.progreso), fin)
        self.ventana.en_segundo_plano(lambda t: self.srv.copia_documentos.recuperables(), preguntar)
