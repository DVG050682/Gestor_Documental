"""Copia completa de los documentos: incremental, sin borrar nada y recuperable."""
import json
import shutil
from datetime import date
from pathlib import Path

import pytest
from PySide6.QtWidgets import QFileDialog

from gestor_documental.errors import Cancelado, ErrorGestor
from gestor_documental.security import document_backup
from tests.conftest import Entorno
from tests.test_interfaz import v  # noqa: F401


@pytest.fixture
def copia(ent):
    disco = ent.raiz / "disco"
    disco.mkdir()
    ent.srv.copia_documentos.elegir(disco)
    ent.incorporar("a.txt", "08_FINANZAS", "uno")
    ent.incorporar("b.txt", "06_VIVIENDA/Luz", "dos")
    return ent.srv.copia_documentos


def cuentas(r):
    return r.copiados, r.sin_cambios, r.recolocados, r.retirados, r.problemas


def en_copia(c, parte="Documentos"):
    raiz = c.raiz / parte
    return sorted(p.relative_to(raiz).as_posix() for p in raiz.rglob("*") if p.is_file() and ".gestor_documental" not in p.parts)


def test_incremental_y_nunca_borra(ent, copia):
    assert copia.toca() and copia.ultima() is None
    assert cuentas(copia.copiar()) == (2, 0, 0, 0, []) and not copia.toca()
    assert en_copia(copia) == ["06_VIVIENDA/Luz/b.txt", "08_FINANZAS/a.txt"] and len(en_copia(copia, "Indice")) == 1
    assert cuentas(copia.copiar()) == (0, 2, 0, 0, [])
    a, b = sorted(ent.docs(), key=lambda d: d.ruta, reverse=True)
    ent.srv.organizador.mover([a.id], "05_TRABAJO")
    assert cuentas(copia.copiar()) == (0, 1, 1, 0, [])  # se recoloca sin volver a copiar
    ent.srv.organizador.a_papelera([b.id])
    (ent.destino / "05_TRABAJO/a.txt").write_text("editado y más largo", "utf-8")
    assert cuentas(copia.copiar()) == (1, 0, 0, 2, [])
    assert en_copia(copia) == ["05_TRABAJO/a.txt"]
    retirados = {Path(x).name: (copia.raiz / "Retirados" / x).read_text("utf-8") for x in en_copia(copia, "Retirados")}
    assert retirados == {"a.txt": "uno", "b.txt": "dos"}
    assert not list(copia.raiz.rglob("*.gd-parcial"))


def test_carpetas_no_validas(ent):
    c = ent.srv.copia_documentos
    with pytest.raises(ErrorGestor):
        c.copiar()
    for mala in (ent.destino, ent.destino / "08_FINANZAS", ent.origen, ent.datos, ent.raiz / "no existe"):
        with pytest.raises(ErrorGestor):
            c.elegir(mala)
    assert not ent.srv.config.carpeta_copia_documentos


def test_disco_ausente_o_de_otra_biblioteca(ent, copia):
    copia.copiar()
    disco = ent.raiz / "disco"
    disco.rename(ent.raiz / "guardado")
    assert not copia.toca() and copia.ultima() is None and "conectado" in copia.aviso()
    with pytest.raises(ErrorGestor):
        copia.copiar()
    assert not disco.exists()  # no se crea otra copia en el hueco del disco
    (ent.raiz / "guardado").rename(disco)
    m = copia.raiz / "copia.json"
    m.write_text(json.dumps({**json.loads(m.read_text("utf-8")), "biblioteca": "otra"}), "utf-8")
    with pytest.raises(ErrorGestor, match="otra biblioteca"):
        copia.copiar()


def test_biblioteca_desconectada_no_retira_nada(ent, copia):
    copia.copiar()
    antes = en_copia(copia)
    ent.destino.rename(ent.raiz / "fuera")
    with pytest.raises(ErrorGestor):
        copia.copiar()
    (ent.raiz / "fuera").rename(ent.destino)
    assert en_copia(copia) == antes and not (copia.raiz / "Retirados").exists()


def test_cancelar_y_manifiesto_perdido(ent, copia):
    pasos = iter([False, True])
    with pytest.raises(Cancelado):
        copia.copiar(cancelado=lambda: next(pasos))
    assert len(en_copia(copia)) == 1 and copia.ultima() is None and copia.toca()
    (copia.raiz / "Documentos/resto.txt.gd-parcial").write_text("a medias")
    assert cuentas(copia.copiar()) == (1, 1, 0, 0, [])
    (copia.raiz / "copia.json").write_text("{roto", "utf-8")
    assert cuentas(copia.copiar()) == (0, 2, 0, 0, [])  # se compara por contenido, sin copiar de nuevo


def test_copia_que_no_coincide_y_sin_espacio(ent, copia, monkeypatch):
    bien = document_backup.copiar_a_disco

    def estropear(origen, destino):
        bien(origen, destino)
        if destino.name.startswith("a.txt"):
            destino.write_text("otra cosa")
    monkeypatch.setattr(document_backup, "copiar_a_disco", estropear)
    r = copia.copiar()
    assert r.copiados == 1 and len(r.problemas) == 1 and copia.ultima() is None and en_copia(copia) == ["06_VIVIENDA/Luz/b.txt"]
    monkeypatch.setattr(document_backup, "copiar_a_disco", bien)
    monkeypatch.setattr(document_backup.shutil, "disk_usage", lambda _: type("U", (), {"free": 1000}))
    with pytest.raises(ErrorGestor, match="espacio"):
        copia.copiar()


def test_comprobar_y_reparar(ent, copia):
    copia.copiar()
    assert copia.comprobar() == (2, [])
    (copia.raiz / "Documentos/08_FINANZAS/a.txt").write_text("unx", "utf-8")  # mismo tamaño, contenido dañado
    bien, mal = copia.comprobar()
    assert bien == 1 and len(mal) == 1
    copia.copiar()
    assert copia.comprobar() == (2, [])


def test_recuperar_los_que_faltan(ent, copia):
    copia.copiar()
    (ent.destino / "08_FINANZAS/a.txt").unlink()
    ent.srv.recuperacion.sincronizar()
    copia.copiar()  # aunque una copia posterior lo haya apartado
    lista = copia.recuperables()
    assert [Path(r).name for _, r, _ in lista] == ["a.txt"]
    (ent.destino / "08_FINANZAS/a.txt").write_text("otro archivo", "utf-8")
    hechos, problemas = copia.recuperar(lista)
    assert hechos == 0 and problemas and (ent.destino / "08_FINANZAS/a.txt").read_text("utf-8") == "otro archivo"
    (ent.destino / "08_FINANZAS/a.txt").unlink()
    ent.srv.recuperacion.sincronizar()
    assert copia.recuperar(copia.recuperables()) == (1, [])
    assert (ent.destino / "08_FINANZAS/a.txt").read_text("utf-8") == "uno" and copia.recuperables() == []


def test_empezar_en_otro_ordenador(ent, copia, tmp_path):
    """Solo con la copia: se adopta «Documentos» como biblioteca y se restaura el índice."""
    ent.srv.alertas.guardar(None, fecha=date(2030, 1, 1), concepto="ITV", documento_id=ent.docs()[0].id)
    copia.copiar()
    ent.cerrar()
    (tmp_path / "otro").mkdir()
    otro = Entorno(tmp_path / "otro")
    shutil.copytree(copia.raiz / "Documentos", otro.destino)
    otro.abrir()
    try:
        otro.srv.copias.restaurar(next((copia.raiz / "Indice").glob("*.zip")))
        assert otro.srv.recuperacion.revisar().correcto and len(otro.docs()) == 2 and len(otro.srv.alertas.listar()) == 1
    finally:
        otro.cerrar()


def test_pantalla(ent, v, copia, monkeypatch):  # noqa: F811
    p = v.ir("Recuperación y papelera")
    assert "Aún no hay" in p.situacion.text()
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", lambda *a: str(ent.raiz / "disco"))
    p._elegir_destino()
    assert "mismo disco" in ent.avisos[-1]
    p._copiar_documentos()
    v.esperar()
    assert "Copiados y comprobados: 2" in ent.avisos[-1] and "Última copia" in p.situacion.text()
    p._comprobar_copia()
    v.esperar()
    assert "2 documentos correctos" in ent.avisos[-1]
    (ent.destino / "08_FINANZAS/a.txt").unlink()
    p._recuperar()
    v.esperar()
    assert "Recuperados: 1" in ent.avisos[-1]
    p._recuperar()
    v.esperar()
    assert "No falta" in ent.avisos[-1]
    p.cada.setValue(0)
    p._fijar_cada()
    assert not copia.toca()
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (str(next((copia.raiz / "Indice").glob("*.zip"))), ""))
    p._restaurar_archivo()
    v.esperar()
    assert "Copia restaurada" in ent.avisos[-1]


def test_copia_sola_al_abrir(ent, v, copia):  # noqa: F811
    v._al_abrir()
    v.esperar()
    assert len(en_copia(copia)) == 2 and not ent.avisos
