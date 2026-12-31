from __future__ import annotations

from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout

from .common import Pagina, Tabla, fecha, rotulo, texto


class PaginaInicio(Pagina):
    TARJETAS = (("organizados", "Documentos organizados"), ("pendientes", "Pendientes en la entrada"),
                ("duplicados", "Grupos de duplicados"),
                ("papelera", "En la papelera"), ("revision", "Operaciones en revisión"),
                ("errores", "Operaciones fallidas"), ("ia", "Gasto de IA este mes"))

    def __init__(self, ventana):
        super().__init__(ventana, "Inicio")
        self.avisos = texto("", "aviso")
        self.caja.addWidget(self.avisos)
        tarjetas, self.valores = QHBoxLayout(), {}
        for clave, rotulo in self.TARJETAS:
            marco = QFrame()
            marco.setObjectName("tarjeta")
            interior = QVBoxLayout(marco)
            self.valores[clave] = QLabel("–")
            self.valores[clave].setObjectName("cifra")
            interior.addWidget(self.valores[clave])
            interior.addWidget(texto(rotulo))
            tarjetas.addWidget(marco)
        self.caja.addLayout(tarjetas)
        self.caja.addWidget(texto("Operaciones recientes", "subtitulo"))
        self.tabla = Tabla(["Archivo", "Operación", "Estado", "Fecha"])
        self.caja.addWidget(self.tabla)

    def refrescar(self) -> None:
        avisos = list(self.srv.avisos)
        if plan := self.srv.reorganizador.a_medias():
            avisos.append(f"Hay una reorganización a medias ({plan.hechos} de {plan.total}). Entra en «Reorganización» para "
                          "continuarla o deshacerla.")
        self.avisos.setText("\n".join(avisos))
        self.avisos.setVisible(bool(avisos))
        for clave, valor in self.srv.organizador.estadisticas().items():
            self.valores[clave].setText(str(valor))
        self.tabla.llenar([(o.id, [o.origen.replace("\\", "/").rsplit("/", 1)[-1], rotulo(o.tipo),
                                   rotulo(o.estado), fecha(o.creada)])
                           for o in self.srv.organizador.operaciones(12)])
        self.valores["ia"].setText(f"{self.srv.ia.consumo()['mes']:.2f} $")
        self.ventana.en_segundo_plano(lambda t: self.srv.bandeja.pendientes(),
                                      lambda n: self.valores["pendientes"].setText(str(n)), silenciosa=True)
        self.ventana.en_segundo_plano(lambda t: len(self.srv.duplicados.buscar(completo=False)),
                                      lambda n: self.valores["duplicados"].setText(str(n)), silenciosa=True)

