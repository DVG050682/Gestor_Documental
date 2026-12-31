"""Duplicados idénticos y parecidos, y retirada sin perder nunca la última copia."""
import random
from itertools import combinations

import pymupdf
import pytest
from PySide6.QtWidgets import QDialog
from test_bandeja import ver
from test_interfaz import v  # noqa: F401

from gestor_documental.ai.classifier import tipo_por_lectura_mecanica
from gestor_documental.documents.duplicate_detector import (PARECIDO_ESCANEO, PARECIDO_TEXTO, Grupo, palabras,
                                                             parejas_de_texto)
from gestor_documental.errors import Cancelado, ErrorGestor

LARGO = ("Contrato de arrendamiento de la vivienda situada en calle Inventada numero 14 entre Pablo Soto y Mei Lin "
         "con renta mensual de 650 euros y fianza de 1300 euros firmado en Ciudad Ficticia el dia 3 de marzo de 2024")


def dibujo(ruta, *figuras, escala=1.0, calidad=90):
    """Foto sin texto con figuras en posiciones dadas."""
    with pymupdf.open() as doc:
        p = doc.new_page(width=400, height=500)
        for x, y, ancho, alto in figuras:
            p.draw_rect(pymupdf.Rect(x, y, x + ancho, y + alto), fill=(0.2, 0.2, 0.2))
        p.get_pixmap(matrix=pymupdf.Matrix(escala, escala)).save(ruta, jpg_quality=calidad)


FIGURAS = [(30 + 90 * (i % 4), 30 + 60 * (i // 4), 25 + 7 * (i % 5), 30) for i in range(28)]


def claves(grupo):
    return {c.nombre for c in grupo.copias}


def test_identicos_entre_bandeja_y_biblioteca(ent):
    ent.incorporar("claro.txt", texto=LARGO)
    (ent.origen / "sub").mkdir()
    ent.archivo("otro.txt", "distinto")
    ent.archivo("sub/otro (1).txt", "distinto")
    grupos = ent.srv.duplicados.buscar()
    assert len(grupos) == 1 and grupos[0].identico and claves(grupos[0]) == {"otro.txt", "otro (1).txt"}
    # El original que se dejó al copiar no cuenta como duplicado de su propia copia.
    ent.archivo("claro.txt", LARGO)
    assert len(ent.srv.duplicados.buscar()) == 1


def test_parecidos_por_texto_y_modelos_distintos(ent):
    ent.archivo("contrato.txt", LARGO)
    ent.archivo("contrato firmado.txt", LARGO + " firmado")
    ent.archivo("nada que ver.txt", "Receta de cocina con patatas huevos cebolla aceite sal pimienta perejil ajo leche harina "
                                    "azucar limon canela mantequilla vainilla chocolate")
    ent.archivo("corto.txt", "Contrato de arrendamiento")
    grupos = ent.srv.duplicados.buscar()
    assert [claves(g) for g in grupos] == [{"contrato.txt", "contrato firmado.txt"}] and not grupos[0].identico
    assert 0.8 <= min(grupos[0].parecido.values()) < 1
    # Lo descartado no vuelve, ni siquiera al reabrir.
    ent.srv.duplicados.no_son(grupos[0].copias)
    assert not ent.srv.duplicados.buscar()
    ent.reabrir()
    assert not ent.srv.duplicados.buscar()


def test_comparar_ensena_los_numeros_que_cambian(ent):
    ent.archivo("enero.txt", LARGO)
    ent.archivo("febrero.txt", LARGO.replace("650", "675"))
    g = ent.srv.duplicados.buscar()[0]
    diferencias = ent.srv.duplicados.comparar(*g.copias)
    assert "650" in diferencias and "675" in diferencias and "arrendamiento" not in diferencias


def test_el_atajo_da_lo_mismo_que_comparar_todos_con_todos():
    azar = random.Random(7)
    vocabulario = [f"p{i}" for i in range(400)]
    textos = {}
    for i in range(160):
        base = set(azar.sample(vocabulario, azar.randint(15, 60)))
        textos[f"{i:03}a"] = frozenset(base)
        textos[f"{i:03}b"] = frozenset(w for w in base if azar.random() < azar.choice((.6, .8, .95))) | {f"x{i}"}
    escaneos = {s for s in textos if azar.random() < .4}
    todos = {(a, b) for a, b in combinations(sorted(textos), 2) if len(textos[a] & textos[b]) / len(textos[a] | textos[b])
             >= (PARECIDO_ESCANEO if {a, b} & escaneos else PARECIDO_TEXTO)}
    assert {(a, b) for a, b, _ in parejas_de_texto(textos, escaneos)} == todos and len(todos) > 50


def test_misma_foto_con_otro_tamano_y_foto_distinta(ent):
    dibujo(ent.origen / "a.jpg", *FIGURAS)
    dibujo(ent.origen / "b.jpg", *FIGURAS, escala=2, calidad=40)
    dibujo(ent.origen / "c.jpg", *[(y * 0.7, x, h * 2, w * 2) for x, y, w, h in FIGURAS])
    dibujo(ent.origen / "blanca1.jpg")
    dibujo(ent.origen / "blanca2.jpg", escala=2)  # dos páginas en blanco no son «el mismo documento»
    assert [claves(g) for g in ent.srv.duplicados.buscar()] == [{"a.jpg", "b.jpg"}]


def test_un_archivo_danado_no_detiene_la_busqueda(ent):
    ent.archivo("roto.pdf", "no es un pdf")
    ent.archivo("roto copia.pdf", "no es un pdf")
    assert len(ent.srv.duplicados.buscar()) == 1
    ent.archivo("nuevo.txt", LARGO)
    with pytest.raises(Cancelado):
        ent.srv.duplicados.buscar(cancelado=lambda: True)


def test_retirar_deja_siempre_una_copia_comprobada(ent):
    a, b = ent.incorporar("a.txt", texto=LARGO), ent.incorporar("b.txt", "03_SALUD", LARGO)
    for n in ("a.txt", "b.txt"):
        (ent.origen / n).unlink(missing_ok=True)
    d = ent.srv.duplicados
    g = d.buscar()[0]
    todas = {c.clave for c in g.copias}
    with pytest.raises(ErrorGestor, match="al menos una"):
        d.retirar(g, todas)
    queda, fuera = g.copias
    contenido = queda.ruta.read_bytes()
    queda.ruta.write_text("manipulado")
    with pytest.raises(ErrorGestor, match="No se ha retirado nada"):
        d.retirar(g, {fuera.clave})
    assert fuera.ruta.exists()
    queda.ruta.write_bytes(contenido)
    r = d.retirar(g, {fuera.clave})
    assert not r.errores and queda.ruta.exists() and not fuera.ruta.exists()
    assert len(ent.docs("PAPELERA")) == 1 and not d.buscar()
    ent.srv.organizador.restaurar([ent.docs("PAPELERA")[0].id])
    assert fuera.ruta.exists() and a != b


def test_no_se_retira_de_la_biblioteca_a_favor_de_algo_sin_aprobar(ent):
    ent.incorporar("a.txt", texto=LARGO)
    ent.archivo("b.txt", LARGO + " firmado")
    g = ent.srv.duplicados.buscar()[0]
    assert g.copias[0].en_biblioteca  # lo ya guardado se ofrece primero
    with pytest.raises(ErrorGestor, match="todavía no está en la biblioteca"):
        ent.srv.duplicados.retirar(g, {g.copias[0].clave})
    ent.srv.duplicados.retirar(g, {g.copias[1].clave})
    assert (ent.origen / "b.txt").exists() and len(ent.docs()) == 1  # el origen no se toca
    assert next(e for e in ver(ent) if e.ruta.endswith("b.txt")).estado == "RECHAZADO"


def test_sobrantes_de_la_bandeja_en_bloque(ent):
    for n in ("78954.jpg.txt", "contrato piso.txt", "copia.txt"):
        ent.archivo(n, LARGO)
    ent.archivo("unico.txt", "unico")
    d = ent.srv.duplicados
    ver(ent)
    assert d.retirar_sobrantes() == 2 and d.retirar_sobrantes() == 0
    vivos = {e.ruta.rsplit("\\", 1)[-1] for e in ver(ent) if e.estado == "NUEVO"}
    assert len(vivos) == 2 and "unico.txt" in vivos and len(list(ent.origen.iterdir())) == 4


def test_no_confunde_identicos_con_descartes(ent):
    ent.archivo("a.txt", "x")
    ent.archivo("b.txt", "x")
    g = ent.srv.duplicados.buscar()[0]
    with pytest.raises(ErrorGestor, match="idénticos"):
        ent.srv.duplicados.no_son(g.copias)
    assert Grupo(g.copias, {}).identico and palabras("a 12 de árbol") == {"12", "arbol"}


@pytest.mark.parametrize("linea,tipo", [
    ("IDESPBAA000589199999999R<<<<<<", "DNI"), ("P<ESPSOTO<MARIN<<PABLO<<<<<<<<<<<<<<<<<<<<<<", "Pasaporte"),
    ("IRESPE000000000X0000000T<<<<<<", "Permiso de residencia"), ("precio << oferta IDESP", None), ("Pasaporte nuevo", None)])
def test_tipo_por_la_linea_mecanica(linea, tipo):
    assert tipo_por_lectura_mecanica(f"TEXTO\n{linea}\n8001014M3001012ESP<<<<<<<<<<<6") == tipo


def test_pagina_duplicados(ent, v, monkeypatch):  # noqa: F811
    for n in ("a.txt", "b.txt"):
        ent.archivo(n, LARGO)
    ent.archivo("c.txt", LARGO + " firmado")
    p = v.ir("Duplicados")
    p._buscar()
    v.esperar()
    assert p.arbol.topLevelItemCount() == 1 and p.arbol.topLevelItem(0).childCount() == 3
    monkeypatch.setattr(QDialog, "exec", lambda self: 1)
    p.arbol.topLevelItem(0).setSelected(True)
    p._comparar()
    p._abrir()
    assert "único" in p.estado.text()
    b = v.ir("Bandeja de entrada")
    b.tabla.selectRow(0)
    v.esperar()
    assert "Duplicados" in b.aviso.text() and not b.aviso.isHidden()
    p = v.ir("Duplicados")
    p.arbol.topLevelItem(0).child(0).setSelected(True)
    p._quedarme()
    v.esperar()
    assert "No son archivos idénticos" in ent.avisos[-1] and p.arbol.topLevelItemCount() == 0
    assert len(list(ent.origen.iterdir())) == 3
    assert v.ir("Inicio").valores["duplicados"].text() == "0"
