"""Duplicados: grupos de archivos idénticos o parecidos y qué hacer con ellos."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem

from ..database.models import TipoRelacion
from ..documents.duplicate_detector import Copia, Grupo
from ..i18n import mensaje, tr
from .columns import Columnas
from .common import (Pagina, abrir_documento, avisar_error, boton, confirmar, fila, informar, mostrar_comparacion,
                     mostrar_en_explorador, resumir, tamano, texto)
from .preview import con_vista

DATO = Qt.ItemDataRole.UserRole


def donde(c: Copia) -> str:
    return tr("Biblioteca") if c.en_biblioteca else tr("Bandeja de entrada")


def lista(copias: list[Copia]) -> str:
    resto = tr(t"\n… y {len(copias) - 12} más") if len(copias) > 12 else ""
    return "\n".join(f"• {c.nombre}  ({donde(c)}: {c.carpeta})" for c in copias[:12]) + resto


class PaginaDuplicados(Pagina):
    def __init__(self, ventana):
        super().__init__(ventana, tr("Duplicados"),
                         tr("«Idénticos» son el mismo archivo repetido. «Parecidos» puede ser el mismo papel escaneado dos "
                         "veces, pero también dos documentos distintos hechos con el mismo modelo: compáralos antes de "
                         "decidir. Nada se borra: lo de la biblioteca va a la papelera y lo de tu carpeta de origen no se toca."))
        self.grupos: list[Grupo] = []
        self.arbol = QTreeWidget()
        self.arbol.setHeaderLabels([tr("Archivo"), tr("Parecido"), tr("Dónde está"), tr("Carpeta"), tr("Tamaño")])
        self.arbol.setAlternatingRowColors(True)
        self.arbol.setSelectionMode(self.arbol.SelectionMode.ExtendedSelection)
        self.arbol.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.columnas = Columnas(self.arbol)
        self.arbol.itemDoubleClicked.connect(lambda *_: self._abrir())
        divisor, casilla, self.panel = con_vista(self.arbol, ventana, self._para_ver)
        self.caja.addWidget(divisor, 1)
        self.estado = texto("")
        pie = fila(self.estado, casilla)
        pie.setStretch(0, 1)
        self.caja.addLayout(pie)
        self.caja.addLayout(fila(
            boton(tr("Buscar duplicados"), self._buscar, True), boton(tr("Abrir"), self._abrir),
            boton(tr("Mostrar en el Explorador"), self._ubicar), boton(tr("Comparar"), self._comparar), None))
        self.caja.addLayout(fila(
            boton(tr("Retirar repetidos idénticos de la bandeja…"), self._sobrantes), None,
            boton(tr("Son versiones…"), self._versiones), boton(tr("No son duplicados"), self._no_son), boton(tr("Retirar la seleccionada…"), self._retirar),
            boton(tr("Quedarme solo con esta…"), self._quedarme)))

    # --- lista ------------------------------------------------------------------------
    def refrescar(self) -> None:
        self.ventana.en_segundo_plano(lambda t: self.srv.duplicados.buscar(completo=False), self._mostrar, silenciosa=True,
                                      al_fallar=lambda e: self.estado.setText(mensaje(e)))

    def _buscar(self) -> None:
        def fin(grupos):
            self._mostrar(grupos)
            if not grupos:
                informar(self, tr("No se han encontrado duplicados."))
        self.ventana.en_segundo_plano(lambda t: self.srv.duplicados.buscar(True, t.progreso, t.cancelada), fin,
                                      cancelable=True)

    def _mostrar(self, grupos: list[Grupo]) -> None:
        self.grupos = grupos
        self.arbol.clear()
        for g in grupos:
            clase = tr("Idénticos") if g.identico else tr("Parecidos")
            cabeza = QTreeWidgetItem([tr(t"{clase} · {len(g.copias)} archivos")])
            cabeza.setData(0, DATO, (g, None))
            letra = cabeza.font(0)
            letra.setBold(True)
            cabeza.setFont(0, letra)
            self.arbol.addTopLevelItem(cabeza)
            for c in g.copias:
                hija = QTreeWidgetItem([c.nombre, f"{g.parecido[c.clave]:.0%}", donde(c), c.carpeta, tamano(c.tamano)])
                hija.setData(0, DATO, (g, c))
                hija.setToolTip(0, str(c.ruta))
                hija.setToolTip(3, c.carpeta)
                cabeza.addChild(hija)
            cabeza.setExpanded(True)
        self.columnas.contenido()
        iguales = sum(g.identico for g in grupos)
        self.estado.setText(tr(t"Grupos idénticos: {iguales} · Parecidos: {len(grupos) - iguales}. «Buscar duplicados» examina "
                            t"también lo que se haya añadido desde la última búsqueda."))

    # --- selección --------------------------------------------------------------------
    def _para_ver(self) -> list:
        """El archivo elegido; con el título del grupo o varios elegidos, los dos primeros, para compararlos."""
        datos = [i.data(0, DATO) for i in self.arbol.selectedItems()]
        copias = [c for _, c in datos if c] or [c for g, _ in datos[:1] for c in g.copias]
        return [(c.nombre, Path(c.ruta)) for c in copias]

    def _elegidas(self) -> tuple[Grupo | None, list[Copia]]:
        """Grupo y copias seleccionadas. Si hay archivos de varios grupos, no se elige ninguno."""
        datos = [i.data(0, DATO) for i in self.arbol.selectedItems()]
        grupos = {id(g): g for g, _ in datos}
        if len(grupos) != 1:
            self.estado.setText(tr("Selecciona archivos de un solo grupo."))
            return None, []
        return next(iter(grupos.values())), [c for _, c in datos if c]

    def _una(self) -> tuple[Grupo | None, Copia | None]:
        grupo, copias = self._elegidas()
        if grupo and len(copias) != 1:
            self.estado.setText(tr("Selecciona un único archivo."))
            return None, None
        return (grupo, copias[0]) if grupo else (None, None)

    def _abrir(self) -> None:
        if (c := self._una()[1]):
            abrir_documento(self, c.ruta)

    def _ubicar(self) -> None:
        if (c := self._una()[1]):
            mostrar_en_explorador(c.ruta)

    def _comparar(self) -> None:
        grupo, copias = self._elegidas()
        if grupo and not copias:
            copias = grupo.copias
        elif len(copias) == 1:
            copias = copias + [c for c in grupo.copias if c != copias[0]]
        if len(copias) < 2:
            return
        a, b = copias[:2]
        mostrar_comparacion(self, self.srv.duplicados.comparar(a, b), [(c.nombre, c.ruta) for c in (a, b)])

    # --- decisiones -------------------------------------------------------------------
    def _no_son(self) -> None:
        grupo, _ = self._elegidas()
        if grupo and confirmar(self, tr(t"¿No volver a avisar de que estos archivos se parecen?\n\n{lista(grupo.copias)}")):
            try:
                self.srv.duplicados.no_son(grupo.copias)
            except Exception as e:
                avisar_error(self, e)
            self.refrescar()

    def _versiones(self) -> None:
        grupo, copias = self._elegidas()
        if grupo is None:
            return
        copias = copias or grupo.copias
        if len(copias) != 2 or not all(c.en_biblioteca for c in copias) or copias[0].sha256 == copias[1].sha256:
            self.estado.setText(tr("Selecciona dos documentos distintos que ya estén en la biblioteca (con Ctrl)."))
            return
        docs = {c.id: self.srv.organizador.documento(c.id) for c in copias}
        a, b = sorted(copias, key=lambda c: (docs[c.id].fecha_documento or docs[c.id].incorporado.date(), c.id))
        if confirmar(self, tr(t"Se guardarán los dos y quedarán enlazados así:\n\nVersión anterior: {a.nombre}\nVersión posterior: "
                           t"{b.nombre}\n\nSi el orden no es ese, luego puedes cambiarlo en «Relaciones» → «Corregir». ¿Continuar?")):
            try:
                self.srv.relaciones.vincular(a.id, b.id, TipoRelacion.VERSION)
            except Exception as e:
                avisar_error(self, e)
            self.refrescar()

    def _retirar(self) -> None:
        grupo, copias = self._elegidas()
        if copias:
            self._confirmar_retirada(grupo, copias)

    def _quedarme(self) -> None:
        grupo, copia = self._una()
        if grupo:
            self._confirmar_retirada(grupo, [c for c in grupo.copias if c != copia])

    def _confirmar_retirada(self, grupo: Grupo, fuera: list[Copia]) -> None:
        quedan = [c for c in grupo.copias if c not in fuera]
        if not quedan:
            self.estado.setText(tr("Tiene que quedar al menos una copia de cada grupo."))
            return
        distintas = {c.sha256 for c in fuera} - {c.sha256 for c in quedan}
        aviso = (tr("\n\n⚠ No son archivos idénticos. Comprueba antes que lo que retiras no contiene nada que falte en lo que se queda.")
                 if distintas else "")
        if confirmar(self, tr(t"Se queda:\n{lista(quedan)}\n\nSe retira:\n{lista(fuera)}\n\nLo de la biblioteca irá a la papelera. "
                           t"Lo de la bandeja se marcará como rechazado y el archivo seguirá en su carpeta.{aviso}\n\n¿Continuar?")):
            def fin(r):
                self.refrescar()
                resumir(self, r, tr("Retirados"))
            self.ventana.en_segundo_plano(
                lambda t: self.srv.duplicados.retirar(grupo, {c.clave for c in fuera}, t.progreso), fin)

    def _sobrantes(self) -> None:
        sobran = [c for _, copias in self.srv.duplicados.sobrantes_identicos() for c in copias]
        if not sobran:
            self.estado.setText(tr("No hay archivos idénticos repetidos en la bandeja."))
            return
        if confirmar(self, tr(t"Hay {len(sobran)} archivos de la bandeja que son copia exacta de otro que se queda:\n\n"
                           t"{lista(sobran)}\n\nSe marcarán como rechazados. No se borra ni se mueve ningún archivo de tu "
                           t"carpeta de origen. ¿Continuar?")):
            def fin(n):
                self.refrescar()
                informar(self, tr(t"{n} archivos repetidos retirados de la bandeja."))
            self.ventana.en_segundo_plano(lambda t: self.srv.duplicados.retirar_sobrantes(), fin)
