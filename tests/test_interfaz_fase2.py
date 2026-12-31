import time

from PySide6.QtWidgets import QInputDialog, QMessageBox, QPushButton
from test_bandeja import ia  # noqa: F401
from test_interfaz import v  # noqa: F401

from gestor_documental.interface.inbox_window import texto_a_fecha, texto_a_personas


def test_analizar_corregir_y_aprobar(ent, v, ia):  # noqa: F811
    ent.archivo("luz.txt", "Factura")
    p = v.ir("Bandeja de entrada")
    p._analizar()  # sin selección: todo lo pendiente
    v.esperar()
    p.tabla.selectRow(0)
    v.esperar()
    assert p.carpeta.currentText() == "06_VIVIENDA/Luz" and p.campos["fecha_documento"].text() == "31/01/2025"
    p.campos["fecha_documento"].setText("99/99/2025")
    p._aprobar(True)
    assert "fecha" in ent.avisos[-1] and not ent.docs()
    p.campos["fecha_documento"].setText("30/01/2025")
    p.campos["personas"].setText("Ana Ruiz Gil; Luis Gil (relacionada)")
    p._aprobar(True)
    v.esperar()
    assert str(ent.docs()[0].fecha_documento) == "2025-01-30" and (ent.origen / "luz.txt").exists()

    q = v.ir("Personas")
    assert q.tabla.rowCount() == 2
    q.tabla.selectRow(0)
    assert q.docs.rowCount() == 1 and "Ana" in q.titulo.text()
    q._confirmar()
    assert q.personas[1]["estado"] == "CONFIRMADA"


def test_no_se_pierde_lo_escrito_al_detectar_archivos(ent, v):  # noqa: F811
    ent.archivo("a.txt", "a")
    p = v.ir("Bandeja de entrada")
    p.tabla.selectRow(0)
    p.carpeta.setCurrentText("05_TRABAJO/Nuevo")
    p.sincronizar()
    v.esperar()
    assert p.carpeta.currentText() == "05_TRABAJO/Nuevo"


def test_mover_avisa_y_se_puede_cancelar(ent, v, monkeypatch):  # noqa: F811
    ent.archivo("a.txt")
    p = v.ir("Bandeja de entrada")
    p.tabla.selectRow(0)
    p.carpeta.setCurrentText("05_TRABAJO")
    preguntas = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: preguntas.append(a[2]) or QMessageBox.StandardButton.No)
    p._aprobar(False)
    v.esperar()
    assert "Dejarán de estar en" in preguntas[0] and str(ent.origen) in preguntas[0] and not ent.docs()
    principal = [b for b in p.findChildren(QPushButton) if b.property("principal")]
    assert [b.text() for b in principal] == ["Aprobar y copiar"]
    ent.incorporar("b.txt")
    q = v.ir("Explorador documental")
    q.tabla.selectRow(0)
    monkeypatch.setattr(QInputDialog, "getItem", lambda *a, **k: ("03_SALUD", True))
    q._mover()
    v.esperar()
    assert len(preguntas) == 2 and ent.docs()[0].ruta.startswith("bib://08_FINANZAS")


def test_explorador_refleja_cambios_manuales(ent, v):  # noqa: F811
    ent.incorporar("a.txt")
    q = v.ir("Explorador documental")
    (ent.destino / "08_FINANZAS" / "a.txt").rename(ent.destino / "03_SALUD" / "z.txt")
    q._actualizar()
    v.esperar()
    assert q.tabla.item(0, 0).text() == "z.txt" and "cambiados de sitio" in q.estado.text()
    time.sleep(0.02)
    (ent.destino / "03_SALUD" / "z.txt").write_text("editado")
    q._actualizar()  # pregunta y se acepta
    v.esperar()
    assert "contenido distinto" in ent.avisos[-1] and ent.srv.recuperacion.revisar().correcto


def test_archivo_nuevo_aparece_solo(ent, v):  # noqa: F811
    p = v.ir("Bandeja de entrada")
    v.vigilante.calma = 0.1
    ent.archivo("nuevo.txt")
    from PySide6.QtWidgets import QApplication
    limite = time.time() + 10
    while p.tabla.rowCount() == 0 and time.time() < limite:
        QApplication.processEvents()
        time.sleep(0.01)
    assert p.tabla.rowCount() == 1


def test_configurar_la_ia(ent, v, claves):  # noqa: F811
    panel = v.ir("Configuración").ia
    panel.activa.setChecked(True)
    panel.proveedor.setCurrentIndex(panel.proveedor.findData("gemini"))
    assert "nivel gratuito" in panel.privacidad.text() and panel.entrada.value() == 1.5
    panel.clave.setText("clave-x")
    panel._guardar()
    c = ent.srv.config
    assert (c.ia_activa, c.ia_proveedor, c.ia_modelo) == (True, "gemini", "gemini-3.8-flash")
    assert claves.datos == {("GestorDocumental", "gemini"): "clave-x"} and panel.clave.text() == ""
    assert "saldrá de este ordenador" in ent.avisos[-2]
    panel.modelo.setCurrentText("modelo-sin-precio")
    panel.entrada.setValue(0)
    panel._guardar()
    assert "precios" in ent.avisos[-1] and c.ia_modelo == "gemini-3.8-flash"


def test_textos_de_la_ficha():
    assert texto_a_personas("Ana Ruiz; ; Luis (Relacionada) ") == [
        {"nombre": "Ana Ruiz", "rol": "titular"}, {"nombre": "Luis", "rol": "relacionada"}]
    assert texto_a_fecha("3/2/2025") == "2025-02-03" and texto_a_fecha("") is None and texto_a_fecha("ayer") == "ayer"
