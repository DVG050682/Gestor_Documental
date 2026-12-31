"""Carpetas coherentes, nombres descriptivos, borradores de la ficha y edición de datos."""
import os
import time

import pytest
from PySide6.QtWidgets import QMessageBox
from test_bandeja import BASE, analizar, ia, ver  # noqa: F401
from test_interfaz import v  # noqa: F401

from gestor_documental.errors import ErrorGestor
from gestor_documental.interface import document_window, main_window
from gestor_documental.organization import coherence as c


def ficha(tipo, carpeta, *titulares, organismo=None, asunto="", **otros):
    return {"tipo_documental": tipo, "asunto": asunto, "organismo": organismo, "fecha_documento": None, "carpeta": carpeta,
            "carpeta_ia": carpeta, "confianza": "media", "motivo": "m", "resumen": "r", "fecha_dudosa": False,
            "personas": [{"nombre": n, "rol": "titular"} for n in titulares], **otros}


def unificar(propuestas, titular="", registradas=(), familia=(), archivados=()):
    datos = {i: (f"documento claro {i}.pdf" if isinstance(p, dict) else p[0], p if isinstance(p, dict) else p[1])
             for i, p in enumerate(propuestas)}
    salida = c.unificar(datos, list(archivados), titular, list(registradas), list(familia))
    repetida = c.unificar({i: (datos[i][0], p) for i, p in salida.items()}, list(archivados), titular,
                          list(registradas), list(familia))
    assert repetida == salida  # repasar lo ya repasado no cambia nada
    return [salida[i] for i in sorted(salida)]


# --- carpetas -------------------------------------------------------------------------
def test_identidad_por_persona_aunque_la_ia_disperse():
    r = unificar([ficha("Pasaporte", "01_PERSONAL/documentos", "Pablo Soto Marín"),
                  ficha("Pasaporte", "11_DOCUMENTACION_GENERAL/ID", "Mei Lin"),
                  ficha("DNI (documento nacional de identidad)", "02_FAMILIA/Hugo", "Hugo Soto Lin"),
                  ficha("Documento nacional de identidad", "01_PERSONAL/Identidad", "HUGO TEO"),
                  ficha("Volante de empadronamiento colectivo", "11_DOCUMENTACION_GENERAL/Padrón", "Hugo Teo Soto Lin"),
                  ficha("Certificado de antecedentes penales", "09_ADMINISTRACION/x", "LIN, MEI"),
                  ficha("Certificado de matrimonio (copia)", "09_ADMINISTRACION/y", "Mei Lin")], titular="Pablo Soto Marin")
    assert [p["carpeta"] for p in r] == [
        "01_PERSONAL/Identidad", "02_FAMILIA/Mei_Lin/Identidad", "02_FAMILIA/Hugo_Teo_Soto_Lin/Identidad",
        "02_FAMILIA/Hugo_Teo_Soto_Lin/Identidad", "09_ADMINISTRACION/Empadronamiento",
        "02_FAMILIA/Mei_Lin/Certificados", "02_FAMILIA/Matrimonio"]
    assert r[2]["revisar"] and "comprueba que «Hugo Soto Lin»" in r[2]["nota"]  # es una suposición y se dice
    assert "revisar" not in r[1] and "La IA había propuesto 11_DOCUMENTACION_GENERAL/ID" in r[1]["nota"]


def test_no_se_adivina_de_quien_es():
    p = unificar([ficha("Pasaporte", "11_DOCUMENTACION_GENERAL/P", organismo="X"),
                  ficha("Pasaporte", "02_FAMILIA/Mei_Lin/Identidad", "Mei Lin", organismo="X")])[0]
    assert p["carpeta"] == "99_PENDIENTE_REVISION" and p["revisar"] and "no se sabe de quién es" in p["nota"]
    # «Ana Gil» podría ser cualquiera de las dos: no se elige.
    r = unificar([ficha("DNI", "01_PERSONAL", "Ana Gil"), ficha("DNI", "01_PERSONAL", "Ana Gil Mora"),
                  ficha("DNI", "01_PERSONAL", "Ana Gil Ruiz")])
    assert len({p["carpeta"] for p in r}) == 3


def test_personas_registradas_alias_y_carpetas_existentes():
    r = unificar([ficha("DNI", "01_PERSONAL", "A. Ruiz Gil")], registradas=[("Ana Ruiz", "Ana Ruiz"), ("A. Ruiz Gil", "Ana Ruiz")],
                 familia=["Matrimonio", "Ruiz_Ana"])
    assert r[0]["carpeta"] == "02_FAMILIA/Ruiz_Ana/Identidad" and "revisar" not in r[0]


def test_parecidos_van_juntos_y_distintos_no():
    of = "Delegación del Gobierno, Oficina de Extranjería"
    r = unificar([ficha("Formulario de solicitud de cita previa", "99_PENDIENTE_REVISION", organismo=of),
                  ficha("Solicitud de cita previa", "09_ADMINISTRACION/Extranjeria", "Mei Lin", organismo=of),
                  ficha("Factura", "06_VIVIENDA/Luz", "Mei Lin", organismo="Eléctrica"),
                  ficha("Factura", "06_VIVIENDA/Agua", "Mei Lin", organismo="Aguas del Norte"),
                  ficha("Informe médico", "03_SALUD/Mei", "Mei Lin", organismo="Clínica Sol"),
                  ficha("Informe médico", "03_SALUD/Pablo", "Pablo Soto", organismo="Clínica Sol")])
    assert [p["carpeta"] for p in r] == ["09_ADMINISTRACION/Extranjeria"] * 2 + [
        "06_VIVIENDA/Luz", "06_VIVIENDA/Agua", "03_SALUD/Mei", "03_SALUD/Pablo"]


def test_manda_la_biblioteca_y_lo_que_decide_el_usuario():
    ya = [c.Archivado("Factura", "Eléctrica", ["Mei Lin"], "08_FINANZAS/Recibos")]
    r = unificar([ficha("Factura", "06_VIVIENDA/Luz", "Mei Lin", organismo="Eléctrica"),
                  ficha("DNI", "05_TRABAJO", "Mei Lin", manual=["carpeta"])], archivados=ya)
    assert [p["carpeta"] for p in r] == ["08_FINANZAS/Recibos", "05_TRABAJO"]
    r = unificar([ficha("Factura", "06_VIVIENDA/Luz", "Mei Lin", organismo="E", confianza="alta"),
                  ficha("Factura", "08_FINANZAS", "Mei Lin", organismo="E", manual=["carpeta"])])
    assert r[0]["carpeta"] == "08_FINANZAS"


def test_un_tramite_sobre_el_dni_no_es_el_dni():
    assert c.clasificar({"tipo_documental": "Solicitud de cita previa para el DNI"}) is None
    assert c.clasificar({"tipo_documental": "Permiso de conducir"}) is None
    assert c.clasificar({"tipo_documental": None}) is None


# --- nombres --------------------------------------------------------------------------
@pytest.mark.parametrize("nombre,claro", [
    ("78954.jpg", False), ("IMG20250806163018.jpg", False), ("IMG_2031.jpg", False), ("01.jpg", False),
    ("WhatsApp Image 2025-07-02 at 21.05.42_ae7fb7f6.jpg", False), ("Documento (3).pdf", False),
    ("informacion.pdf.pdf", False), ("Scan_0012.pdf", False), ("3f2a9c1e-77b1-4c.pdf", False),
    ("MarioDNI.jpg", True), ("luz2.txt", True), ("GUIA_BUENAS_PRACTICAS.pdf0.pdf", True), ("Año 2024 nómina.pdf", True)])
def test_nombre_claro(nombre, claro):
    assert c.nombre_claro(nombre) is claro


def test_nombres_descriptivos():
    f = ficha("Factura", "x", "Mei Lin", asunto="Luz de enero, calle Mayor 3", fecha_documento="2026-01-31")
    assert c.nombre_descriptivo("78954.jpg", f) == "2026-01-31 Factura - Luz de enero.jpg"
    assert c.nombre_descriptivo("78954.jpg", {**f, "fecha_dudosa": True}) == "Factura - Luz de enero.jpg"
    assert c.nombre_descriptivo("03.jpg", ficha("Documento Nacional de Identidad", "x"), "Mei Lin") == "DNI - Mei Lin - 03.jpg"
    assert c.nombre_descriptivo("1234.pdf", ficha('Acta: "A/B"', "x", asunto="?" * 300)) .startswith("Acta A B")
    assert c.nombre_descriptivo("1234.pdf", ficha(None, "x")) is None
    assert c.nombre_descriptivo("1234.jpg", ficha("Desconocido", "x", asunto="Imagen ilegible sin texto")) is None
    assert len(c.nombre_descriptivo("1234.pdf", ficha("palabra " * 40, "x", asunto="otra " * 90))) <= 104
    assert c.limpiar_nombre("Cita.pdf1.pdf.pdf") == "Cita.pdf" and c.limpiar_nombre("Informe v1.2.docx") == "Informe v1.2.docx"


def test_se_copia_con_el_nombre_nuevo_y_el_original_no_cambia(ent, ia):  # noqa: F811
    f = ent.archivo("78954.txt", "luz")
    analizar(ent)
    e = ver(ent)[0]
    assert e.propuesta["nombre"] == "2025-01-31 Factura - Luz de enero.txt"
    assert not ent.srv.bandeja.aprobar([e.id]).errores
    d, op = ent.docs()[0], ent.srv.organizador.operaciones()[0]
    assert f.exists() and d.ruta == f"bib://06_VIVIENDA/Luz/{e.propuesta['nombre']}" and d.nombre_original == "78954.txt"
    assert op.origen.endswith("78954.txt") and ent.srv.recuperacion.revisar().correcto


def test_mover_con_nombre_nuevo_se_deshace_al_original(ent, ia):  # noqa: F811
    f = ent.archivo("78954.txt", "luz")
    analizar(ent)
    ent.srv.bandeja.aprobar([ver(ent)[0].id], copiar=False)
    assert not f.exists()
    ent.srv.recuperacion.deshacer(ent.srv.organizador.operaciones()[0].id)
    assert f.read_text(encoding="utf-8") == "luz"


def test_nombre_escrito_por_el_usuario(ent, ia):  # noqa: F811
    ent.archivo("78954.txt")
    analizar(ent)
    i, m = ver(ent)[0].id, ent.srv.bandeja.modificar
    automatico = ver(ent)[0].propuesta["nombre"]
    assert m([i], {"nombre": "Mi recibo"})[i].propuesta["nombre"] == "Mi recibo.txt"
    assert ver(ent)[0].propuesta["nombre"] == "Mi recibo.txt"  # el repaso lo respeta
    for malo in ("a/b", "foto.pdf", "que?"):
        with pytest.raises(ErrorGestor):
            m([i], {"nombre": malo})
    assert m([i], {"nombre": ""})[i].propuesta["nombre"] == automatico


# --- bandeja --------------------------------------------------------------------------
def test_se_repasa_lo_ya_analizado_sin_consultar_otra_vez(ent, ia):  # noqa: F811
    ia.respuesta = lambda m: {**BASE, "tipo_documental": "Pasaporte", "personas": [{"nombre": "Mei Lin", "rol": "titular"}],
                              "carpeta": "11_DOCUMENTACION_GENERAL" if "uno" in m else "01_PERSONAL/x"}
    ent.archivo("pasaporte a.txt", "uno")
    ent.archivo("pasaporte b.txt", "dos")
    analizar(ent)
    assert {e.propuesta["carpeta"] for e in ver(ent)} == {"02_FAMILIA/Mei_Lin/Identidad"}
    ent.srv.config.nombre_titular = "Mei Lin"
    assert {e.propuesta["carpeta"] for e in ver(ent)} == {"01_PERSONAL/Identidad"} and len(ia.mensajes) == 2
    ent.srv.bandeja.aprobar([e.id for e in ver(ent)])
    from sqlalchemy import func, select
    from gestor_documental.database.models import Decision
    with ent.srv.bd.sesion() as s:  # la unificación no cuenta como corrección del usuario
        assert not s.scalar(select(func.count()).select_from(Decision).where(Decision.carpeta_propuesta != Decision.carpeta_final))


def test_las_lecturas_antiguas_se_repiten_probando_los_giros(ent, ia):  # noqa: F811
    from gestor_documental.database.models import TextoExtraido
    ent.archivo("a.txt", "texto bueno")
    e = ver(ent)[0]
    with ent.srv.bd.sesion() as s:
        s.add(TextoExtraido(sha256=e.sha256, texto="ilegible", metodo="OCR"))
    analizar(ent)
    assert "texto bueno" in ia.mensajes[0]


def test_lo_supuesto_o_sin_dueno_no_entra_en_confianza_alta(ent, ia):  # noqa: F811
    ia.respuesta = {**BASE, "tipo_documental": "DNI", "personas": []}
    ent.archivo("dni.txt")
    analizar(ent)
    assert ver(ent)[0].propuesta["confianza"] == "alta" and not ent.srv.bandeja.confianza_alta()


def test_analizar_respeta_lo_escrito_antes(ent, ia):  # noqa: F811
    ent.archivo("luz.txt")
    i = ver(ent)[0].id
    ent.srv.bandeja.modificar([i], {"asunto": "Lo mío", "carpeta": "05_TRABAJO"})
    ent.srv.bandeja.analizar([i])
    p = ver(ent)[0].propuesta
    assert (p["asunto"], p["carpeta"], p["organismo"]) == ("Lo mío", "05_TRABAJO", "Eléctrica Ficticia")


# --- interfaz -------------------------------------------------------------------------
def abrir(v, nombre):  # noqa: F811
    p = v.ventana_entrada = v.pila.currentWidget()
    p.tabla.clearSelection()
    p.tabla.selectRow(next(i for i in range(p.tabla.rowCount()) if p.tabla.item(i, 0).text() == nombre))
    v.esperar()
    return p


def test_la_ficha_no_pierde_lo_escrito(ent, v):  # noqa: F811
    ent.archivo("a.txt", "a")
    ent.archivo("b.txt", "b")
    v.ir("Bandeja de entrada")
    p = abrir(v, "a.txt")
    p.campos["asunto"].setText("escrito")
    p.campos["fecha_documento"].setText("99/99/2025")
    abrir(v, "b.txt")
    assert "a.txt" in ent.avisos[-1] and "fecha" in ent.avisos[-1]  # lo no válido se avisa; el resto se guarda
    assert p.campos["asunto"].text() == ""
    p.campos["organismo"].setText("otro")
    v.ir("Inicio")
    v.ir("Bandeja de entrada")
    assert abrir(v, "a.txt").campos["asunto"].text() == "escrito"
    assert abrir(v, "b.txt").campos["organismo"].text() == "otro"
    p.campos["asunto"].setText("al cerrar")
    v.close()
    assert any((e.propuesta or {}).get("asunto") == "al cerrar" for e in ver(ent))


def test_un_cambio_de_carpeta_nunca_es_silencioso(ent, v, ia, monkeypatch):  # noqa: F811
    ia.respuesta = {**BASE, "tipo_documental": "Pasaporte", "personas": [], "carpeta": "11_DOCUMENTACION_GENERAL"}
    ent.archivo("78954.txt")
    analizar(ent)
    v.ir("Bandeja de entrada")
    p = abrir(v, "78954.txt")
    assert p.carpeta.currentText() == "99_PENDIENTE_REVISION" and "no se sabe de quién" in p.explicacion.text()
    p.campos["personas"].setText("Mei Lin")
    preguntas, respuesta = [], [QMessageBox.StandardButton.No]
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: preguntas.append(a[2]) or respuesta[0])
    p._aprobar(True)
    v.esperar()
    assert "02_FAMILIA/Mei_Lin/Identidad/Pasaporte - Mei Lin.txt" in preguntas[-1] and not ent.docs()
    p._aprobar(True)  # ya lo tiene a la vista: no se vuelve a preguntar
    v.esperar()
    assert len(preguntas) == 1 and ent.docs()[0].ruta == "bib://02_FAMILIA/Mei_Lin/Identidad/Pasaporte - Mei Lin.txt"


def test_corregir_uno_actualiza_los_parecidos_en_la_lista(ent, v, ia):  # noqa: F811
    ent.archivo("uno.txt", "1")
    ent.archivo("dos.txt", "2")
    analizar(ent)
    v.ir("Bandeja de entrada")
    p = abrir(v, "uno.txt")
    p.carpeta.setCurrentText("08_FINANZAS/Recibos")
    abrir(v, "dos.txt")
    assert p.carpeta.currentText() == "08_FINANZAS/Recibos"
    assert {p.tabla.item(i, 3).text() for i in range(2)} == {"08_FINANZAS/Recibos"}


def test_inicio_no_cuenta_lo_ya_copiado(ent, v, ia):  # noqa: F811
    for n in "abc":
        ent.archivo(f"{n}.txt", n)
    analizar(ent)
    ids = [e.id for e in ver(ent)]
    ent.srv.bandeja.aprobar(ids[:1])
    ent.srv.bandeja.marcar(ids[1:2], "RECHAZADO")
    assert v.ir("Inicio").valores["pendientes"].text() == "1"


def test_editar_datos_de_un_documento_aprobado(ent, v, ia, monkeypatch):  # noqa: F811
    ent.archivo("luz.txt")
    analizar(ent)
    ent.srv.bandeja.aprobar([ver(ent)[0].id])
    ana = ent.srv.personas.listar()[0]["id"]
    antes = ent.docs()[0]

    def usar(dialogo):
        dialogo.campos["fecha_documento"].setText("99/99/2025")
        dialogo.accept()
        assert "fecha" in ent.avisos[-1] and not dialogo.result()
        dialogo.campos["fecha_documento"].setText("15/02/2025")
        dialogo.campos["organismo"].setText("Otra")
        dialogo.campos["personas"].setText("Ana Ruiz Gil (relacionada); Mei Lin")
        dialogo.accept()
        return dialogo.result()
    monkeypatch.setattr(document_window.DialogoDatos, "exec", usar)
    p = v.ir("Explorador documental")
    p.tabla.selectRow(0)
    p._editar()
    d = ent.docs()[0]
    assert (d.organismo, str(d.fecha_documento), d.tipo_documental, d.ruta) == ("Otra", "2025-02-15", "Factura", antes.ruta)
    assert p.tabla.item(0, 3).text() == "Otra" and d.actualizado == antes.actualizado
    gente = {x["nombre"]: x for x in ent.srv.personas.listar()}
    assert set(gente) == {"Ana Ruiz Gil", "Mei Lin"} and gente["Ana Ruiz Gil"]["id"] == ana
    assert ent.srv.personas.documentos(ana)[0][1] == "relacionada"
    op = ent.srv.organizador.operaciones()[0]
    assert op.tipo == "EDICION" and "antes «Eléctrica Ficticia»" in op.motivo
    assert not ent.srv.bandeja.editar_documento(d.id, ent.srv.bandeja.datos_documento(d.id))  # sin cambios, sin anotar
    ent.srv.recuperacion.deshacer(op.id - 1)  # corregir datos no impide deshacer la copia
    assert not ent.docs()


def test_editar_datos_no_oculta_un_cambio_externo(ent):
    ent.incorporar("a.txt")
    d = ent.docs()[0]
    time.sleep(0.02)
    ruta = ent.srv.biblioteca.fisica(d.ruta)
    ruta.write_text("CONTENIDO FICTICIO")  # mismo tamaño: solo lo delata la fecha
    assert os.path.getsize(ruta) == d.tamano
    ent.srv.bandeja.editar_documento(d.id, {**ent.srv.bandeja.datos_documento(d.id), "asunto": "x"})
    assert ent.srv.recuperacion.revisar(rapido=True).modificados


def test_nombre_del_titular_y_manual(ent, v, monkeypatch):  # noqa: F811
    p = v.ir("Configuración")
    p.nombre.setText(" Mei  Lin ")
    p._guardar()
    ent.reabrir()
    assert ent.srv.config.nombre_titular == "Mei Lin"
    abiertos = []
    monkeypatch.setattr(main_window.QDesktopServices, "openUrl", lambda u: abiertos.append(u.toLocalFile()) or True)
    v.manual.click()
    assert abiertos[0].endswith("docs/MANUAL.html") and main_window.ruta_manual().is_file()
