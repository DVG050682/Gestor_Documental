from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QTabWidget, QVBoxLayout, QWidget

from ..documents.statistics import REPARTOS, gasto_ia, repartir
from ..i18n import mensaje, tr
from .alerts_window import ESTADOS, plazo
from .common import Pagina, Tabla, Valor, dia, fecha, fila, rotulo, tamano, texto

GASTO = "Gasto de IA por mes"


class PaginaInicio(Pagina):
    TARJETAS = (("organizados", "Documentos organizados"), ("pendientes", "Pendientes en la entrada"),
                ("vencen", "Vencidos o en 30 días"), ("por_confirmar", "Fechas por confirmar"), ("duplicados", "Grupos de duplicados"),
                ("papelera", "En la papelera"), ("revision", "Operaciones en revisión"), ("errores", "Operaciones fallidas"),
                ("ia", "Gasto de IA este mes"))

    def __init__(self, ventana):
        super().__init__(ventana, tr("Inicio"))
        self.avisos = texto("", "aviso")
        self.caja.addWidget(self.avisos)
        self.pestanas = QTabWidget()
        self.caja.addWidget(self.pestanas, 1)
        resumen, estadisticas = QWidget(), QWidget()
        self.pestanas.addTab(resumen, tr("Resumen"))
        self.pestanas.addTab(estadisticas, tr("Estadísticas"))
        caja = QVBoxLayout(resumen)

        tarjetas, self.valores = QGridLayout(), {}
        for n, (clave, nombre) in enumerate(self.TARJETAS):
            marco = QFrame()
            marco.setObjectName("tarjeta")
            interior = QVBoxLayout(marco)
            self.valores[clave] = QLabel("–")
            self.valores[clave].setObjectName("cifra")
            interior.addWidget(self.valores[clave])
            interior.addWidget(texto(tr(nombre)))
            tarjetas.addWidget(marco, n // 5, n % 5)
        caja.addLayout(tarjetas)
        listas = QHBoxLayout()
        self.vencimientos = Tabla([tr("Fecha"), tr("Faltan"), tr("Qué vence"), tr("Estado"), tr("Persona")])
        self.vencimientos.doubleClicked.connect(lambda: ventana.abrir_pagina(tr("Alertas y vencimientos")))
        self.tabla = Tabla([tr("Archivo"), tr("Operación"), tr("Estado"), tr("Fecha")])
        for titulo, tabla in ((tr("Próximos vencimientos"), self.vencimientos), (tr("Operaciones recientes"), self.tabla)):
            columna = QVBoxLayout()
            columna.addWidget(texto(titulo, "subtitulo"))
            columna.addWidget(tabla)
            listas.addLayout(columna, 1)
        caja.addLayout(listas, 1)

        caja = QVBoxLayout(estadisticas)
        self.reparto = QComboBox()
        for r in (*REPARTOS, GASTO):
            self.reparto.addItem(tr(r), r)
        self.reparto.currentIndexChanged.connect(lambda: self._estadisticas())
        self.cuadro = Tabla(["", tr("Documentos"), tr("Tamaño")], 0)
        self.cuadro.ordenable()
        self.total = texto("")
        caja.addLayout(fila(texto(tr("Repartir por")), self.reparto, None))
        caja.addWidget(self.cuadro, 1)
        caja.addWidget(self.total)
        self.pestanas.currentChanged.connect(lambda _: self._estadisticas())

    def refrescar(self) -> None:
        avisos = list(self.srv.avisos)
        if plan := self.srv.reorganizador.a_medias():
            avisos.append(tr(t"Hay una reorganización a medias ({plan.hechos} de {plan.total}). Entra en «Reorganización» para "
                          t"continuarla o deshacerla."))
        self.avisos.setText("\n".join(map(mensaje, avisos)))
        self.avisos.setVisible(bool(avisos))
        for clave, valor in self.srv.organizador.estadisticas().items():
            self.valores[clave].setText(str(valor))
        self.tabla.llenar([(o.id, [o.origen.replace("\\", "/").rsplit("/", 1)[-1], rotulo(o.tipo),
                                   rotulo(o.estado), fecha(o.creada)])
                           for o in self.srv.organizador.operaciones(12)])
        self.valores["ia"].setText(f"{self.srv.ia.consumo()['mes']:.2f} $")
        self._vencimientos()
        self._estadisticas()
        self.ventana.en_segundo_plano(lambda t: self.srv.bandeja.pendientes(),
                                      lambda n: self.valores["pendientes"].setText(str(n)), silenciosa=True)
        self.ventana.en_segundo_plano(lambda t: len(self.srv.duplicados.buscar(completo=False)),
                                      lambda n: self.valores["duplicados"].setText(str(n)), silenciosa=True)
        self.ventana.en_segundo_plano(lambda t: self.srv.alertas.detectar(cancelado=t.cancelada),
                                      lambda n: self._vencimientos() if n else None, silenciosa=True)

    def _vencimientos(self) -> None:
        r = self.srv.alertas.resumen()
        self.valores["vencen"].setText(str(r["vencidas"] + r["proximas"]))
        self.valores["por_confirmar"].setText(str(r["por_confirmar"]))
        self.vencimientos.llenar([(a.id, [dia(a.fecha), plazo(a), mensaje(a.concepto), tr(ESTADOS[a.estado]), a.persona])
                                  for a in self.srv.alertas.listar()[:12]])

    def _estadisticas(self) -> None:
        if self.pestanas.currentIndex() != 1:
            return
        por = self.reparto.currentData()
        if por == GASTO:
            datos = gasto_ia(self.srv.bd)
            titulos = [tr("Mes"), tr("Consultas"), tr("Coste")]
            filas = [(m, [f"{m[5:]}/{m[:4]}", Valor(str(n), n, True), Valor(f"{c:.3f} $", c, True)]) for m, n, c in datos]
            total = tr(t"{sum(c for _, _, c in datos):.3f} $ en total.")
        else:
            datos = repartir(self.srv.bd, por)
            titulos = [tr(por), tr("Documentos"), tr("Tamaño")]
            filas = [(n, [tr(n), Valor(str(c), c, True), tamano(b)]) for n, c, b in datos]
            total = (tr("Un documento de varias personas cuenta en cada una.") if por == tr("Persona") else
                     tr(t"{sum(c for _, c, _ in datos)} documentos, {tamano(sum(b for _, _, b in datos))}."))
        for i, titulo in enumerate(titulos):
            self.cuadro.horizontalHeaderItem(i).setText(titulo)
        self.cuadro.llenar(filas)
        self.total.setText(total)
