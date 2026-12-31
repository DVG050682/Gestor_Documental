"""Plan, simulación, ejecución por lote, cortes a mitad y vuelta atrás."""
import sqlite3

import pytest
from sqlalchemy import select
from test_caidas import matar_en
from test_interfaz import v  # noqa: F401

from gestor_documental.database.models import Documento, Operacion
from gestor_documental.errors import Cancelado, ErrorGestor
from gestor_documental.interface import reorganization_window


def rutas(ent):
    return sorted(d.ruta.removeprefix("bib://") for d in ent.docs())


def poner(ent, nombre, carpeta, **datos):
    ent.incorporar(nombre, carpeta, f"contenido de {nombre} {carpeta}")
    ruta = f"bib://{ent.srv.biblioteca.carpeta(carpeta).relative_to(ent.destino).as_posix()}/{nombre}"
    with ent.srv.bd.sesion() as s:
        d = s.scalar(select(Documento).where(Documento.ruta == ruta))
        for k, x in datos.items():
            setattr(d, k, x)
        return d.id


def tres(ent):
    for n in ("doc1.txt", "doc2.txt", "doc3.txt"):
        poner(ent, n, "03_SALUD/Medicos")


def test_mover_carpeta_ejecutar_y_deshacer(ent):
    tres(ent)
    poner(ent, "doc1.txt", "03_SALUD/Consultas")
    r = ent.srv.reorganizador
    plan = r.mover_carpeta("03_SALUD/Medicos", "03_SALUD/Consultas")
    antes = rutas(ent)
    assert len(plan) == 3 and not any(m.problema for m in plan)
    assert next(m for m in plan if m.nombre == "doc1.txt").aviso  # el nombre ya existe: se avisa y no se pisa
    assert r.previsto(plan) == [("03_SALUD/Consultas", 1, 4), ("03_SALUD/Medicos", 3, 0)]
    assert rutas(ent) == antes and (ent.destino / "03_SALUD/Medicos").exists()  # simular no mueve nada
    copias = len(ent.srv.copias.listar())
    res = r.ejecutar(plan)
    assert not res.errores and len(res.correctas) == 3 and len(ent.srv.copias.listar()) == copias + 1
    assert rutas(ent) == [f"03_SALUD/Consultas/{n}" for n in ("doc1 (2).txt", "doc1.txt", "doc2.txt", "doc3.txt")]
    assert not (ent.destino / "03_SALUD/Medicos").exists() and ent.srv.recuperacion.revisar().correcto
    ultimo = r.ultimo()
    assert (ultimo.estado, ultimo.hechos, ultimo.total) == ("COMPLETADO", 3, 3)
    assert not r.revertir(ultimo.id).errores
    assert rutas(ent) == antes and r.ultimo().estado == "REVERTIDO" and ent.srv.recuperacion.revisar().correcto


def test_propone_nombres_y_carpetas_equivalentes_sin_tocar_lo_demas(ent):
    poner(ent, "a.txt", "03_SALUD/Médicos")
    poner(ent, "b.txt", "03_SALUD/Médicos")
    (ent.destino / "03_SALUD" / "medicos").mkdir()  # hecha a mano en el Explorador
    (ent.destino / "03_SALUD" / "medicos" / "c.txt").write_text("a mano")
    i = poner(ent, "78954.txt", "08_FINANZAS", tipo_documental="Factura", asunto="Reparación de la caldera")
    poner(ent, "Recibo del gimnasio.txt", "08_FINANZAS")
    r = ent.srv.reorganizador
    plan = {m.documento_id: m for m in r.proponer()}
    assert plan[i].carpeta == "08_FINANZAS" and "caldera" in plan[i].nombre.lower() and plan[i].nombre.endswith(".txt")
    cambios = {(m.nombre_actual, m.carpeta_actual, m.carpeta) for m in plan.values() if m.carpeta != m.carpeta_actual}
    assert cambios == {("c.txt", "03_SALUD/medicos", "03_SALUD/Médicos")}
    assert not any(m.nombre_actual == "Recibo del gimnasio.txt" for m in plan.values())
    # Lo descartado no se vuelve a proponer.
    r.descartar([plan[i]])
    assert i not in {m.documento_id for m in r.proponer()}
    assert not r.ejecutar(r.proponer()).errores
    assert r.proponer() == []  # aplicado el plan, no queda nada que proponer
    assert not (ent.destino / "03_SALUD" / "medicos").exists() and (ent.destino / "03_SALUD").exists()


def test_no_saca_a_pendientes_lo_que_no_entiende(ent):
    poner(ent, "Pasaporte antiguo.txt", "11_DOCUMENTACION_GENERAL/Varios", tipo_documental="Pasaporte")
    assert not [m for m in ent.srv.reorganizador.proponer() if m.carpeta.startswith("99_")]


def test_la_simulacion_detecta_problemas(ent):
    tres(ent)
    r = ent.srv.reorganizador
    plan = r.mover_carpeta("03_SALUD/Medicos", "03_SALUD/" + "x" * 60)
    (ent.destino / "03_SALUD/Medicos/doc1.txt").write_text("cambiado fuera")
    (ent.destino / "03_SALUD/Medicos/doc2.txt").unlink()
    with open(ent.destino / "03_SALUD/Medicos/doc3.txt", "rb"):
        r.simular(plan)
    problemas = {m.nombre: m.problema for m in plan}
    assert "ha cambiado" in problemas["doc1.txt"] and "no está en el disco" in problemas["doc2.txt"]
    assert "abierto en otro programa" in problemas["doc3.txt"]
    with pytest.raises(ErrorGestor, match="ningún movimiento"):
        r.ejecutar(plan)
    plan[2].carpeta = "03_SALUD/" + "/".join(["y" * 60] * 4)
    r.simular(plan[2:])
    assert "demasiado larga" in plan[2].problema


@pytest.mark.parametrize("origen,destino", [("03_SALUD/Medicos", "03_SALUD/medicos"), ("03_SALUD", "03_SALUD/Medicos/x"),
                                            ("no_existe", "03_SALUD"), ("03_SALUD/Medicos", "../fuera"),
                                            ("08_FINANZAS", "03_SALUD")])
def test_carpetas_imposibles(ent, origen, destino):
    tres(ent)
    with pytest.raises(ErrorGestor):
        ent.srv.reorganizador.mover_carpeta(origen, destino)


def test_un_cambio_entre_el_plan_y_la_ejecucion_no_se_pisa(ent):
    tres(ent)
    r = ent.srv.reorganizador
    plan = r.mover_carpeta("03_SALUD/Medicos", "03_SALUD/Consultas")
    (ent.destino / "03_SALUD/Medicos/doc1.txt").write_text("editado a última hora")
    res = r.ejecutar(plan)
    assert len(res.errores) == 1 and len(res.correctas) == 2
    assert (ent.destino / "03_SALUD/Medicos/doc1.txt").read_text() == "editado a última hora"  # y su carpeta sigue


def test_pausar_continuar_y_cerrar(ent):
    tres(ent)
    r = ent.srv.reorganizador
    antes = rutas(ent)
    veces = iter([False, True])
    with pytest.raises(Cancelado):
        r.ejecutar(r.mover_carpeta("03_SALUD/Medicos", "03_SALUD/Consultas"), cancelado=lambda: next(veces))
    assert (r.a_medias().hechos, r.a_medias().total) == (1, 3)
    with pytest.raises(ErrorGestor, match="sin terminar"):
        r.ejecutar(r.mover_carpeta("03_SALUD/Medicos", "03_SALUD/Otra"))
    assert len(r.continuar(r.a_medias().id).correctas) == 3 and not r.a_medias()
    r.revertir(r.ultimo().id)
    assert rutas(ent) == antes
    with pytest.raises(Cancelado):
        r.ejecutar(r.mover_carpeta("03_SALUD/Medicos", "03_SALUD/Consultas"), cancelado=lambda: True)
    r.cerrar(r.a_medias().id)
    assert not r.a_medias() and rutas(ent) == antes


@pytest.mark.parametrize("punto,movidos", [("plan_guardado", 0), ("registrada", 0), ("renombrada", 1), ("elemento_movido", 1),
                                           ("carpeta_registrada", 3)])
@pytest.mark.parametrize("continuar", [True, False])
def test_corte_a_mitad(ent, punto, movidos, continuar):
    tres(ent)
    antes = rutas(ent)
    matar_en(ent, "reorganizar", "renombrando", punto)
    r = ent.abrir().reorganizador
    assert sum("Consultas" in x for x in rutas(ent)) == movidos and ent.srv.recuperacion.revisar().correcto
    pendiente = r.a_medias()
    assert pendiente.total == 3
    if continuar:
        res = r.continuar(pendiente.id)
        assert not res.errores and all("Consultas" in x for x in rutas(ent))
        assert not (ent.destino / "03_SALUD/Medicos").exists()
    else:
        assert not r.revertir(pendiente.id).errores and rutas(ent) == antes
    assert not r.a_medias() and ent.srv.recuperacion.revisar().correcto
    with ent.srv.bd.sesion() as s:  # nada queda a medias en el historial
        assert not s.scalars(select(Operacion).where(Operacion.estado.in_(("REGISTRADA", "COPIADA", "PUBLICADA")))).all()


def test_actualizar_desde_la_version_anterior(ent):
    """Una base de la Fase 2 se actualiza sin perder nada y con copia previa."""
    tres(ent)
    antes = rutas(ent)
    ent.cerrar()
    with sqlite3.connect(ent.datos / "gestor.db") as c:
        for t in ("vencimientos_revisados", "alertas", "busqueda", "revisiones_ia", "relaciones", "plan_elementos", "planes", "descartes", "huellas"):
            c.execute(f"DROP TABLE {t}")
        c.execute("UPDATE alembic_version SET version_num='0002'")
    c.close()
    ent.abrir()
    assert rutas(ent) == antes and ent.srv.reorganizador.ultimo() is None
    assert any("antes-de-actualizar" in str(x) for x in ent.srv.copias.listar())


def test_pagina_reorganizacion(ent, v, monkeypatch):  # noqa: F811
    tres(ent)
    p = v.ir("Reorganización")
    assert p.marco.isHidden() and not p.b_ejecutar.isEnabled()

    def aceptar(self):
        self.origen.setCurrentText("03_SALUD/Medicos")
        self.destino.setCurrentText("03_SALUD/Consultas")
        return 1
    monkeypatch.setattr(reorganization_window.DialogoCarpeta, "exec", aceptar)
    p._carpeta()
    v.esperar()
    assert p.tabla.rowCount() == 3
    p._todo()
    assert not p.b_ejecutar.isEnabled()
    p._todo()
    p.tabla.item(0, 0).setCheckState(reorganization_window.Qt.CheckState.Unchecked)
    p.tabla.selectRow(0)
    assert p.estado.text().startswith("De: 03_SALUD/Medicos/doc1.txt")
    p._ejecutar()
    v.esperar()
    assert "03_SALUD/Medicos: 3 → 1" in ent.avisos[-1] and "2 documentos" in p.estado.text()
    assert sum("Consultas" in x for x in rutas(ent)) == 2 and p.tabla.rowCount() == 0
    p._deshacer()
    v.esperar()
    assert all("Medicos" in x for x in rutas(ent)) and "deshecha" in p.situacion.text() and p.b_deshacer.isHidden()
    p._proponer()
    v.esperar()
    # A medias: se avisa en Inicio y no deja empezar otra.
    r = ent.srv.reorganizador
    with pytest.raises(Cancelado):
        r.ejecutar(r.mover_carpeta("03_SALUD/Medicos", "03_SALUD/Consultas"), cancelado=lambda: True)
    assert "a medias" in v.ir("Inicio").avisos.text()
    p = v.ir("Reorganización")
    assert not p.b_proponer.isEnabled() and not p.b_continuar.isHidden()
    p._continuar()
    v.esperar()
    assert all("Consultas" in x for x in rutas(ent)) and p.b_proponer.isEnabled()
    assert "a medias" not in v.ir("Inicio").avisos.text()
