"""Relaciones y versiones: se proponen, decide el usuario y ningún archivo cambia."""
import pytest
from PySide6.QtWidgets import QDialog
from sqlalchemy import select
from test_bandeja import ia, ver  # noqa: F401
from test_busqueda import poner
from test_interfaz import v  # noqa: F401

from gestor_documental.ai.ai_provider import ErrorIA
from gestor_documental.database.models import Relacion
from gestor_documental.errors import Cancelado, ErrorGestor
from gestor_documental.interface import document_window, relations_window
from gestor_documental.relations.relationship_manager import codigos

CONTRATO = ("Contrato de arrendamiento de la vivienda situada en calle Inventada numero 14 entre Pablo Soto y Mei Lin con "
            "renta mensual de 650 euros y fianza de 1300 euros firmado en Ciudad Ficticia el dia 3 de marzo de 2024")


def leer(ent):
    ent.srv.buscador.leer_pendientes()
    return ent.srv.relaciones


def test_codigos_que_identifican_un_asunto():
    assert codigos("Póliza nº 88812345-A en vigor")["88812345A"] == "póliza 88812345-A"
    assert "EXP20240045" in codigos("Número de expediente: EXP/2024/0045")
    assert codigos("Vehículo matrícula 1234 BCD")["1234BCD"] == "matrícula 1234 BCD"
    for nada in ("Factura de fecha 31/01/2025", "Contrato 31/01/2025", "Solicitud con DNI 12345678Z", "Solicitud DNI 99999999",
                 "Solicitud tel. 912345678", "en 2024 BCD emitió", "contrato 12"):
        assert not codigos(nada), nada


def test_enlaza_lo_que_comparte_un_codigo(ent):
    a = poner(ent, "seguro.txt", "07_VEHICULOS", "Póliza nº 88812345 del coche", fecha_documento="2024-01-01")
    b = poner(ent, "parte.txt", "07_VEHICULOS", "Siniestro asociado a la póliza 88812345", fecha_documento="2025-01-01")
    poner(ent, "otro.txt", "07_VEHICULOS", "Póliza nº 77712345")
    r = leer(ent)
    assert r.buscar_local() == 1 and r.buscar_local() == 0
    x = r.listar()[0]
    assert (x.a.id, x.b.id, x.tipo, x.estado) == (a, b, "RELACION", "PROPUESTA") and "88812345" in x.motivo
    assert "relacionados: 1 (1 por revisar)" in r.resumen(a)
    r.rechazar([x.id])
    assert not r.listar() and r.buscar_local() == 0 and not r.resumen(a)  # lo rechazado no vuelve
    ent.archivo("carta.txt", "Renovación de la póliza 88812345")
    e = next(e for e in ver(ent) if e.ruta.endswith("carta.txt"))
    ent.srv.bandeja.texto(e)
    assert "seguro.txt" in r.de_entrada(e.id) and "póliza 88812345" in r.de_entrada(e.id)


def test_versiones_por_nombre_y_contenido(ent):
    b = poner(ent, "Contrato piso firmado.txt", "06_VIVIENDA", CONTRATO + " firmas")
    a = poner(ent, "Contrato piso borrador.txt", "06_VIVIENDA", CONTRATO)
    poner(ent, "Informe final.txt", "06_VIVIENDA", CONTRATO.replace("a", "e"))
    poner(ent, "Informe.txt", "06_VIVIENDA", "Texto completamente distinto con otras palabras que no tienen nada que ver entre ellas "
                                             "salvo quizá alguna suelta porque habla de patatas huevos cebollas pimientos tomates")
    r = leer(ent)
    assert r.buscar_local() == 1
    x = r.listar()[0]
    assert (x.a.id, x.b.id, x.tipo) == (a, b, "VERSION")  # el borrador va antes, aunque se guardara después
    assert r.ultima_version(a) is None  # propuesta no es confirmada
    r.confirmar([x.id])
    assert r.ultima_version(a).id == b and r.ultima_version(b) is None and "versión más reciente" in r.resumen(a)
    assert len(ent.docs()) == 4  # las dos versiones se conservan


def test_factura_rectificativa(ent):
    a = poner(ent, "f1.txt", "08_FINANZAS", "Factura nº F2025-0012", tipo_documental="Factura", fecha_documento="2025-01-01")
    b = poner(ent, "f2.txt", "08_FINANZAS", "Rectifica la factura F2025-0012", tipo_documental="Factura rectificativa",
              fecha_documento="2025-02-01")
    leer(ent).buscar_local()
    x = ent.srv.relaciones.listar()[0]
    assert (x.a.id, x.b.id, x.tipo) == (a, b, "VERSION")


def test_corregir_y_no_admitir_circulos(ent):
    a, b, c = (poner(ent, f"{n}.txt", "08_FINANZAS", n * 9) for n in "abc")
    r = ent.srv.relaciones
    r.vincular(a, b, "VERSION")
    r.vincular(b, c, "VERSION")
    assert r.ultima_version(a).id == c
    with pytest.raises(ErrorGestor, match="círculo"):
        r.vincular(c, a, "VERSION")
    assert len(r.listar()) == 2  # el intento no deja rastro
    primero = next(x for x in r.listar() if x.a.id == a)
    r.corregir(primero.id, "VERSION", invertir=True)
    assert r.ultima_version(a) is None and r.ultima_version(b).id in (a, c)  # ahora b es anterior a los dos
    r.corregir(primero.id, "RELACION")
    assert r.ultima_version(a) is None
    r.vincular(b, a, "RELACION")  # repetirlo no duplica
    assert len(r.listar()) == 2
    with pytest.raises(ErrorGestor):
        r.vincular(a, a, "RELACION")
    ent.srv.organizador.a_papelera([c])
    assert len(r.listar()) == 1 and r.ultima_version(b) is None
    ent.srv.organizador.restaurar([c])
    assert r.ultima_version(b).id == c


def test_confirmar_version_deja_de_avisar_como_duplicado(ent):
    a = poner(ent, "x.txt", "06_VIVIENDA", CONTRATO)
    b = poner(ent, "y.txt", "06_VIVIENDA", CONTRATO + " adenda")
    assert len(ent.srv.duplicados.buscar()) == 1
    ent.srv.relaciones.vincular(a, b, "VERSION")
    assert not ent.srv.duplicados.buscar()


def test_relaciones_con_ia(ent, ia):  # noqa: F811
    a = poner(ent, "cita.txt", "03_SALUD", "contenido confidencial uno", tipo_documental="Cita", asunto="Dermatología")
    b = poner(ent, "informe.txt", "03_SALUD", "contenido confidencial dos", tipo_documental="Informe", asunto="Dermatología")
    poner(ent, "sin ficha.txt", "03_SALUD")
    r = leer(ent)
    assert r.previsto_ia()[:2] == (2, 0) and r.previsto_ia()[2] > 0

    def pareja(x, y, **kw):
        return {"anterior": x, "posterior": y, "tipo": "relacionado", "confianza": "alta", "motivo": "Misma consulta", **kw}
    ia.respuesta = {"parejas": [pareja(a, b), pareja(b, a), pareja(a, 999), pareja(a, a), "basura", pareja(a, None)]}
    assert r.buscar_ia() == 1
    assert "confidencial" not in ia.mensajes[0] and "Dermatología" in ia.mensajes[0]
    x = r.listar()[0]
    assert (x.a.id, x.b.id, x.origen, x.estado) == (a, b, "IA", "PROPUESTA")
    assert r.buscar_ia() == 0 and len(ia.mensajes) == 1  # ya revisados: no se vuelve a pagar
    c = poner(ent, "receta.txt", "03_SALUD", tipo_documental="Receta")
    ia.respuesta = {"parejas": [pareja(b, c, confianza="baja"), pareja(a, b)]}
    assert r.buscar_ia() == 0 and "YA REVISADOS" in ia.mensajes[1]
    poner(ent, "mas.txt", "03_SALUD", tipo_documental="Receta")
    ia.respuesta = ErrorIA("sin conexión", detener=True)
    with pytest.raises(ErrorIA):
        r.buscar_ia()
    assert r.previsto_ia()[0] == 1  # sigue pendiente
    with pytest.raises(Cancelado):
        r.buscar_ia(cancelado=lambda: True)


def test_sin_leer_no_se_puede_asegurar_que_no_tenga_palabras_prohibidas(ent, ia):  # noqa: F811
    ent.srv.config.ia_exclusiones = "secreto"
    poner(ent, "a.txt", "03_SALUD", "contiene secreto", tipo_documental="Informe confidencial")
    poner(ent, "b.txt", "03_SALUD", "nada especial", tipo_documental="Cita")
    assert ent.srv.relaciones.previsto_ia()[:2] == (0, 2)
    leer(ent)
    assert ent.srv.relaciones.previsto_ia()[:2] == (1, 1)


def test_paginas(ent, v, ia, monkeypatch):  # noqa: F811
    a = poner(ent, "Contrato piso borrador.txt", "06_VIVIENDA", CONTRATO, tipo_documental="Contrato")
    b = poner(ent, "Contrato piso firmado.txt", "06_VIVIENDA", CONTRATO + " firmas", tipo_documental="Contrato")
    c = poner(ent, "suelto.txt", "06_VIVIENDA", "zz", tipo_documental="Nota")
    monkeypatch.setattr(QDialog, "exec", lambda self: 1)
    p = v.ir("Relaciones")
    assert "No hay nada que mostrar" in p.estado.text()
    p._buscar()
    v.esperar()
    assert p.tabla.rowCount() == 1 and "1 propuesta nueva" in ent.avisos[-1]
    p.tabla.selectRow(0)
    assert "Lo propone el programa" in p.estado.text()
    p._comparar()
    p._confirmar()
    assert p.tabla.rowCount() == 0
    p.ver.setCurrentIndex(1)
    assert p.tabla.rowCount() == 1 and p.tabla.item(0, 4).text() == "Confirmada"
    ia.respuesta = {"parejas": [{"anterior": a, "posterior": c, "tipo": "relacionado", "confianza": "media", "motivo": "m"}]}
    p._buscar_ia()
    v.esperar()
    v.esperar()
    assert "3 fichas de documentos" in ent.avisos[-2] and p.ver.currentIndex() == 0 and p.tabla.rowCount() == 1
    p.tabla.selectRow(0)
    p._corregir("VERSION", True)
    assert ent.srv.relaciones.ultima_version(c).id == b
    # Desde el Explorador
    q = v.ir("Explorador documental")
    q.tabla.selectRow(next(i for i in range(3) if "borrador" in q.tabla.item(i, 0).text()))
    v.esperar()
    assert "Hay una versión más reciente: Contrato piso firmado.txt" in q.vinculos.text() and not q.vinculos.isHidden()
    q._relacionados()
    ficha = document_window.fichas(ent.srv.bd)[b]
    d = relations_window.DialogoRelacionados(q, ent.srv, ficha)
    assert "Es la versión más reciente" in d.estado.text() and d.tabla.item(0, 1).text() == "Versión anterior"
    d.tabla.selectRow(0)
    d._decidir(ent.srv.relaciones.rechazar)
    assert d.tabla.rowCount() == 0 and "Todavía no tiene" in d.estado.text()
    e = relations_window.DialogoElegir(d, ent.srv, ficha)
    assert e.tabla.rowCount() == 2
    e.que_es.setCurrentText(relations_window.ANTERIOR)
    e.tabla.selectRow(next(i for i in range(2) if e.tabla.item(i, 0).text() == "suelto.txt"))
    e.accept()
    assert ent.srv.relaciones.ultima_version(c).id == b
    with ent.srv.bd.sesion() as s:
        assert len(s.scalars(select(Relacion)).all()) == 3 and len(ent.docs()) == 3


def test_duplicados_pasan_a_versiones(ent, v):  # noqa: F811
    a = poner(ent, "x.txt", "06_VIVIENDA", CONTRATO, fecha_documento="2025-05-05")
    b = poner(ent, "y.txt", "06_VIVIENDA", CONTRATO + " adenda", fecha_documento="2024-05-05")
    ent.srv.duplicados.buscar()
    p = v.ir("Duplicados")
    p.arbol.topLevelItem(0).setSelected(True)
    p._versiones()
    v.esperar()
    assert ent.srv.relaciones.ultima_version(b).id == a and p.arbol.topLevelItemCount() == 0 and len(ent.docs()) == 2
