"""Anchos de columna y vista previa en las listas."""
import json

import pymupdf
from PySide6.QtWidgets import QApplication, QLabel
from test_busqueda import poner
from test_interfaz import v  # noqa: F401

from gestor_documental.documents.document_reader import previa
from gestor_documental.interface.main_window import VentanaPrincipal


def anchos(tabla):
    return [tabla.columnWidth(i) for i in range(tabla.columnCount())]


def buscar(v, frase):  # noqa: F811
    p = v.ir("Buscador inteligente")
    p.frase.setText(frase)
    p._buscar()
    v.esperar()
    return p


def test_mover_una_columna_no_mueve_las_demas(ent, v):  # noqa: F811
    v.resize(1240, 760)
    poner(ent, "cita.txt", "03_SALUD", tipo_documental="Cita")
    poner(ent, "cita con un nombre larguísimo " + "x" * 90 + ".txt", "03_SALUD", tipo_documental="Cita")
    p = buscar(v, "cita")
    t, antes = p.tabla, anchos(p.tabla)
    assert sum(antes) >= t.viewport().width() and max(antes) <= max(380, t.viewport().width() - sum(antes) + max(antes))
    t.setColumnWidth(1, 300)
    despues = anchos(t)
    assert despues[1] == 300 and [a for i, a in enumerate(despues) if i != 1] == [a for i, a in enumerate(antes) if i != 1]
    QApplication.processEvents()
    assert t.horizontalScrollBar().maximum() > 0  # lo que no cabe se alcanza con la barra
    v.resize(1500, 760)
    buscar(v, "cita")
    assert anchos(t) == despues  # ni la ventana ni otra búsqueda cambian lo que eligió el usuario
    p.tabla.columnas.guardar()

    otra = VentanaPrincipal(ent.srv)  # se recuerda al volver a abrir
    otra.show()
    otra.menu.setCurrentRow(v.menu.currentRow())
    nueva = otra.pila.currentWidget().tabla
    assert anchos(nueva) == despues
    nueva.llenar([(1, ["x" * 90, "", "", "", ""])])
    nueva.columnas.completas()
    assert nueva.columnWidth(0) > 500
    nueva.columnas.automatico()
    assert nueva.columnWidth(0) != despues[0] or nueva.columnWidth(1) != 300
    assert not json.loads(ent.srv.config.ruta.read_text("utf-8"))["columnas"]
    while otra._tareas:
        v.esperar()
        QApplication.processEvents()
    otra.close()


def test_anchos_guardados_que_no_valen(ent, v):  # noqa: F811
    clave = v.ir("Buscador inteligente").tabla.columnas._clave
    for malo in ([1, 2], ["a"] * 5, [10**9] * 5, "x", None):
        ent.srv.config.columnas = {clave: malo}
        c = v.ir("Buscador inteligente").tabla.columnas
        c._restaurado = False
        c.contenido()
        assert not c.del_usuario


def test_previa_segun_el_tipo(ent):
    d = pymupdf.open()
    d.new_page().insert_text((50, 50), "hola")
    d.save(ent.origen / "a.pdf")
    assert previa(ent.origen / "a.pdf", 300)[:4] == b"\x89PNG"
    assert previa(ent.archivo("b.txt", "z" * 4000)).endswith("z…") and previa(ent.archivo("v.txt", " ")) == "El archivo está vacío."
    assert "No hay vista previa" in previa(ent.archivo("c.zip", "x")) and "No hay vista previa" in previa(ent.archivo("roto.pdf", "x"))
    assert "dañado" in previa(ent.archivo("roto.docx", "x")) and "no está" in previa(ent.origen / "nada.pdf")


def visto(panel):
    return " ".join(w.text() for w in panel.widget().findChildren(QLabel))


def test_vista_previa_en_cada_pantalla(ent, v):  # noqa: F811
    texto = "contrato de alquiler de una vivienda con muchas palabras distintas para comparar entre las dos versiones guardadas aquí"
    a = poner(ent, "uno.txt", "06_VIVIENDA", texto, "Ana Ruiz", tipo_documental="Contrato")
    b = poner(ent, "dos.txt", "06_VIVIENDA", texto + " final", "Ana Ruiz", tipo_documental="Contrato")
    d = pymupdf.open()
    d.new_page().insert_text((50, 50), "hola")
    d.save(ent.origen / "foto.pdf")
    ent.srv.organizador.incorporar([ent.origen / "foto.pdf"], "03_SALUD")
    ent.srv.duplicados.buscar()

    p = v.ir("Explorador documental")
    assert "Selecciona un documento" in visto(p.panel)
    p.tabla.selectRow(next(i for i in range(3) if p.tabla.item(i, 0).text() == "foto.pdf"))
    v.esperar()
    assert p.panel._imagenes and p.panel._imagenes[0][0].pixmap().width() <= p.panel.viewport().width()
    p.tabla.selectRow(next(i for i in range(3) if p.tabla.item(i, 0).text() == "uno.txt"))
    p.tabla.selectRow(next(i for i in range(3) if p.tabla.item(i, 0).text() == "dos.txt"))  # deprisa: solo queda el último
    v.esperar()
    assert "final" in visto(p.panel) and "uno.txt" not in visto(p.panel) and not p.panel._imagenes

    p = buscar(v, "contrato")
    p.tabla.selectRow(0)
    v.esperar()
    assert "contrato de alquiler" in visto(p.panel)

    p = v.ir("Cronología")
    p.arbol.topLevelItem(0).child(0).setSelected(True)
    v.esperar()
    assert p.arbol.topLevelItem(0).child(0).text(1) in visto(p.panel)

    p = v.ir("Duplicados")
    p.arbol.topLevelItem(0).setSelected(True)  # el grupo entero: las dos, para compararlas
    v.esperar()
    assert "uno.txt" in visto(p.panel) and "dos.txt" in visto(p.panel)

    ent.srv.relaciones.vincular(a, b, "VERSION")
    p = v.ir("Relaciones")
    p.ver.setCurrentIndex(1)
    p.tabla.selectRow(0)
    v.esperar()
    assert "uno.txt" in visto(p.panel) and "dos.txt" in visto(p.panel)

    p = v.ir("Personas")
    p.tabla.selectRow(0)
    p.docs.selectRow(0)
    v.esperar()
    assert "contrato de alquiler" in visto(p.panel)

    ent.srv.organizador.a_papelera([a])
    p = v.ir("Recuperación y papelera")
    p.papelera.selectRow(0)
    v.esperar()
    assert "contrato de alquiler" in visto(p.panel)
    assert not ent.avisos


def test_ocultar_la_vista_previa(ent, v):  # noqa: F811
    poner(ent, "uno.txt", "06_VIVIENDA", "contenido visible")
    p = v.ir("Explorador documental")
    casilla = next(w for w in p.findChildren(type(v.ir("Cronología").antiguos)) if w.text() == "Vista previa")
    v.ir("Explorador documental")
    casilla.setChecked(False)
    p.tabla.selectRow(0)
    v.esperar()
    assert p.panel.isHidden() and "contenido" not in visto(p.panel)
    assert v.ir("Buscador inteligente").panel.isHidden()  # vale para todas las pantallas
    v.ir("Explorador documental")
    p.tabla.selectRow(0)
    casilla.setChecked(True)
    v.esperar()
    assert "contenido visible" in visto(p.panel)
    assert json.loads(ent.srv.config.ruta.read_text("utf-8"))["vista_previa"] is True
