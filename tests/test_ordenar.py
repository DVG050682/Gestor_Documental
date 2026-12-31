"""Ordenar las listas con un clic en el título de la columna."""
from datetime import date, datetime

from sqlalchemy import select
from test_interfaz import v  # noqa: F401

from gestor_documental.database.models import Documento
from gestor_documental.interface import document_window


def columna(tabla, n=0):
    return [tabla.item(i, n).text() for i in range(tabla.rowCount())]


def preparar(ent):
    datos = [("Ámbar 10.txt", "03_SALUD", 5000, date(2024, 12, 1), "zeta"), ("ambar 2.txt", "08_FINANZAS", 90, date(2025, 1, 31), None),
             ("Zorro.txt", "06_VIVIENDA", 200, None, "Alfa"), ("casa.txt", "01_PERSONAL", 1500, date(1999, 6, 15), "ébano")]
    for i, (nombre, carpeta, tamano, fecha, organismo) in enumerate(datos):
        ent.incorporar(nombre, carpeta, nombre)
        with ent.srv.bd.sesion() as s:
            d = s.scalar(select(Documento).where(Documento.nombre_original == nombre))
            d.tamano, d.fecha_documento, d.organismo, d.incorporado = tamano, fecha, organismo, datetime(2026, 1, 1 + i)


def test_explorador(ent, v):  # noqa: F811
    preparar(ent)
    p = v.ir("Explorador documental")
    t = p.tabla
    pulsar = t.horizontalHeader().sectionClicked.emit
    assert columna(t) == ["casa.txt", "Zorro.txt", "ambar 2.txt", "Ámbar 10.txt"]  # lo último incorporado, primero
    pulsar(0)
    assert columna(t) == ["ambar 2.txt", "Ámbar 10.txt", "casa.txt", "Zorro.txt"]
    t.selectRow(3)
    pulsar(0)
    assert columna(t)[0] == "Zorro.txt" and t.elegidos() == [t.item(0, 0).data(256)]  # la selección sigue al documento
    pulsar(4)
    assert columna(t, 4) == ["31/01/2025", "01/12/2024", "15/06/1999", ""]
    pulsar(4)
    assert columna(t, 4) == ["15/06/1999", "01/12/2024", "31/01/2025", ""]
    pulsar(3)
    assert columna(t, 3) == ["Alfa", "ébano", "zeta", ""]
    pulsar(5)
    assert columna(t, 5) == ["5 KB", "1 KB", "200 B", "90 B"]
    pulsar(5)
    p.filtro.setText("a")
    p.refrescar()
    v.esperar()
    assert columna(t, 5)[0] == "90 B" and t.horizontalHeader().isSortIndicatorShown()
    # Se recuerda al volver a abrir el programa.
    assert ent.srv.config.cargar(ent.srv.config.ruta).orden_documentos == "Tamaño|asc"
    assert document_window.PaginaDocumentos(v).tabla.orden == (5, False)


def test_se_ordena_todo_aunque_solo_se_vea_una_parte(ent, v, monkeypatch):  # noqa: F811
    preparar(ent)
    monkeypatch.setattr(document_window, "MAXIMO", 2)
    p = document_window.PaginaDocumentos(v)
    p._listar()
    p.tabla.horizontalHeader().sectionClicked.emit(0)
    assert columna(p.tabla) == ["ambar 2.txt", "Ámbar 10.txt"] and "4 documentos (se muestran los 2" in p.estado.text()


def test_orden_guardado_que_ya_no_existe(ent, v):  # noqa: F811
    ent.srv.config.orden_documentos = "Otra cosa"
    assert document_window.PaginaDocumentos(v).tabla.orden == (6, True)


def test_bandeja_conserva_ficha_y_vuelve_al_orden_normal(ent, v):  # noqa: F811
    for n in ("b.txt", "a.txt", "c.txt"):
        ent.archivo(n, n)
    p = v.ir("Bandeja de entrada")
    normal, pulsar = columna(p.tabla), p.tabla.horizontalHeader().sectionClicked.emit
    p.tabla.selectRow(normal.index("c.txt"))
    p.campos["asunto"].setText("escrito a medias")
    pulsar(0)
    assert columna(p.tabla) == ["a.txt", "b.txt", "c.txt"]
    assert p.nombre.text() == "c.txt" and p.campos["asunto"].text() == "escrito a medias"
    pulsar(0)
    assert columna(p.tabla) == ["c.txt", "b.txt", "a.txt"]
    pulsar(2)  # sin ninguna confianza todavía
    pulsar(0)
    pulsar(0)
    pulsar(0)
    assert columna(p.tabla) == normal and not p.tabla.horizontalHeader().isSortIndicatorShown()
    v.esperar()
