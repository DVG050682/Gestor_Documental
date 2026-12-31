"""Recorre la interfaz real sin pantalla, con los diálogos respondidos automáticamente."""
import os
import threading
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox

from gestor_documental.interface import settings_window
from gestor_documental.interface.main_window import VentanaPrincipal
from gestor_documental.interface.settings_window import DialogoInicial
from gestor_documental.services import Servicios


@pytest.fixture
def v(ent, monkeypatch):
    app = QApplication.instance() or QApplication([])
    ent.avisos = []
    si = QMessageBox.StandardButton.Yes
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: ent.avisos.append(a[2]) or si)
    monkeypatch.setattr(QMessageBox, "information", lambda *a: ent.avisos.append(a[2]))
    ventana = VentanaPrincipal(ent.srv)
    ventana.show()

    def esperar():
        limite = time.time() + 15
        while ventana._tareas and time.time() < limite:
            app.processEvents()
            time.sleep(0.005)
        assert not ventana._tareas
    ventana.esperar = esperar

    def ir(titulo):
        fila = next(i for i in range(ventana.menu.count()) if ventana.menu.item(i).text() == titulo)
        ventana.menu.setCurrentRow(-1)
        ventana.menu.setCurrentRow(fila)
        esperar()
        return ventana.pila.currentWidget()
    ventana.ir = ir
    yield ventana
    esperar()
    ventana.close()


def test_recorrido_completo(ent, v, monkeypatch):
    for n in ("a.txt", "b.txt"):
        ent.archivo(n, n)
    p = v.ir("Bandeja de entrada")
    assert p.tabla.rowCount() == 2
    p.tabla.selectAll()
    p.carpeta.setCurrentText("06_VIVIENDA/Luz")
    p._aprobar(True)
    v.esperar()
    assert p.tabla.rowCount() == 0 and len(ent.docs()) == 2 and not ent.avisos
    assert (ent.origen / "a.txt").exists()  # copiar es lo normal: el original se queda

    p = v.ir("Explorador documental")
    p.filtro.setText("a.txt")
    p.refrescar()
    assert p.tabla.rowCount() == 1
    p.tabla.selectAll()
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Recibo.txt", True))
    p._renombrar()
    v.esperar()
    p.filtro.setText("recibo")
    p.refrescar()
    p.tabla.selectAll()
    p._papelera()
    v.esperar()
    assert len(ent.docs()) == 1

    p = v.ir("Recuperación y papelera")
    p.papelera.selectAll()
    p._restaurar()
    v.esperar()
    assert len(ent.docs()) == 2
    p._comprobar()
    v.esperar()
    assert "Todo correcto" in p.resumen.text()
    p._crear_copia()
    v.esperar()
    p.copias.selectRow(0)
    p._restaurar_copia()
    v.esperar()
    assert len(ent.docs()) == 2 and "Copia restaurada" in ent.avisos[-1]

    p = v.ir("Historial")
    p.tabla.selectRow(0)
    p._deshacer()  # la restauración desde la papelera
    v.esperar()
    assert len(ent.docs("PAPELERA")) == 1
    assert v.ir("Inicio").valores["organizados"].text() == "1"


def test_eliminar_exige_la_palabra(ent, v, monkeypatch):
    ent.incorporar()
    ent.srv.organizador.a_papelera([ent.docs()[0].id])
    p = v.ir("Recuperación y papelera")
    for palabra, quedan in (("vale", 1), ("ELIMINAR", 0)):
        monkeypatch.setattr(QInputDialog, "getText", lambda *a, w=palabra, **k: (w, True))
        p.papelera.selectAll()
        p._eliminar()
        v.esperar()
        assert len(ent.docs("PAPELERA")) == quedan


def test_deshacer_modificado_pregunta_y_conserva(ent, v):
    ent.incorporar()
    (ent.destino / "08_FINANZAS" / "factura.txt").write_text("editado")
    p = v.ir("Historial")
    p.tabla.selectRow(0)
    p._deshacer()
    v.esperar()
    assert (ent.origen / "factura.txt").read_text() == "editado"


def test_migrar_desde_la_ventana(ent, v, monkeypatch):
    ent.incorporar()
    nueva = ent.raiz / "nueva"
    nueva.mkdir()
    monkeypatch.setattr(settings_window, "elegir_carpeta", lambda *a: str(nueva))
    p = v.ir("Configuración")
    p._migrar()
    v.esperar()
    assert ent.srv.biblioteca.raiz == nueva and p.destino.text() == str(nueva)


def test_resultados_en_el_hilo_grafico_y_sin_operaciones_simultaneas(ent, v):
    v.ir("Inicio")
    hilos, segunda = [], []
    v.en_segundo_plano(lambda t: hilos.append(threading.get_ident()) or time.sleep(0.2),
                       lambda _: hilos.append(threading.get_ident()))
    v.en_segundo_plano(lambda t: segunda.append(1), lambda _: None)
    assert not v.close()  # no se puede cerrar a mitad
    v.esperar()
    assert hilos[0] != threading.get_ident() == hilos[1] and not segunda


def test_primera_configuracion(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    avisos = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: avisos.append(a[2]))
    (tmp_path / "in").mkdir()
    srv = Servicios(tmp_path / "datos")
    srv.iniciar()
    d = DialogoInicial(srv)
    d.origen.setText(str(tmp_path / "in"))
    d.destino.setText(str(tmp_path / "in" / "mal"))
    d.accept()
    assert avisos and not srv.configurado
    d.destino.setText(str(tmp_path / "bib"))
    d.accept()
    assert srv.configurado and (Path(srv.config.carpeta_destino) / "03_SALUD").is_dir()
    srv.cerrar()
