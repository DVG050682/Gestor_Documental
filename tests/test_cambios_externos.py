"""Cambios hechos en el Explorador de Windows, vigilancia y actualización desde la Fase 1."""
import os
import sqlite3
import threading
import time
from contextlib import closing

from alembic import command
from alembic.config import Config

from gestor_documental.database.database import MIGRACIONES
from gestor_documental.monitoring.folder_watcher import VigilanteCarpeta


def test_el_indice_sigue_los_cambios_manuales(ent):
    for n in "abc":
        ent.incorporar(f"{n}.txt", texto=n)
    base, rec = ent.destino / "08_FINANZAS", ent.srv.recuperacion
    assert rec.sincronizar()[1] == 0
    (base / "a.txt").rename(ent.destino / "03_SALUD" / "a2.txt")
    (base / "b.txt").rename(ent.raiz / "guardado.txt")
    (base / "nuevo.txt").write_text("nuevo")
    time.sleep(0.02)
    (base / "c.txt").write_text("C")  # mismo tamaño: se detecta por la fecha
    informe, cambios = rec.sincronizar()
    assert cambios == 3 and len(informe.modificados) == 1
    assert sorted(d.ruta for d in ent.docs()) == [
        "bib://03_SALUD/a2.txt", "bib://08_FINANZAS/c.txt", "bib://08_FINANZAS/nuevo.txt"]
    assert len(ent.docs("FALTANTE")) == 1 and rec.sincronizar()[1] == 0  # no se anota dos veces
    (ent.raiz / "guardado.txt").rename(base / "b.txt")
    assert rec.sincronizar()[1] == 1 and len(ent.docs()) == 4 and not ent.docs("FALTANTE")
    rec.deshacer(2)  # el alta de b.txt se puede seguir deshaciendo
    assert (ent.origen / "b.txt").exists()


def test_ausente_reaparece_en_otra_carpeta_con_su_ruta_ocupada(ent):
    ent.incorporar("a.txt", texto="viejo")
    original = ent.destino / "08_FINANZAS" / "a.txt"
    original.rename(ent.raiz / "fuera.txt")
    ent.srv.recuperacion.sincronizar()
    ent.incorporar("a.txt", texto="otro")
    assert original.read_text() == "otro" and len(ent.docs("FALTANTE")) == 1
    (ent.raiz / "fuera.txt").rename(ent.destino / "03_SALUD" / "a.txt")
    ent.srv.recuperacion.sincronizar()
    assert {d.ruta: d.id for d in ent.docs()} == {"bib://03_SALUD/a.txt": 1, "bib://08_FINANZAS/a.txt": 2}
    assert ent.srv.recuperacion.revisar().correcto


def test_vigilante_agrupa_los_avisos(tmp_path):
    avisos, llegado = [], threading.Event()
    v = VigilanteCarpeta(lambda: avisos.append(1) or llegado.set(), calma=0.3)
    v.iniciar(tmp_path)
    for i in range(5):
        (tmp_path / f"{i}.txt").write_text("x")
    assert llegado.wait(10)
    time.sleep(0.6)
    assert len(avisos) == 1
    v.detener()
    (tmp_path / "z.txt").write_text("x")
    time.sleep(0.5)
    assert len(avisos) == 1


def test_actualizar_una_base_de_la_fase_1(ent):
    ent.cerrar()
    bd = ent.datos / "gestor.db"
    for sufijo in ("", "-wal", "-shm"):
        if os.path.exists(f"{bd}{sufijo}"):
            os.unlink(f"{bd}{sufijo}")
    from sqlalchemy import create_engine
    motor, cfg = create_engine(f"sqlite:///{bd.as_posix()}"), Config()
    cfg.set_main_option("script_location", str(MIGRACIONES))
    with motor.begin() as c:
        cfg.attributes["connection"] = c
        command.upgrade(cfg, "0001")
    motor.dispose()
    (ent.destino / "03_SALUD" / "x.txt").write_text("x")
    with closing(sqlite3.connect(bd)) as c:
        c.execute("INSERT INTO documentos VALUES (1,'u','x.txt','bib://03_SALUD/x.txt',NULL,?,1,'ACTIVO',"
                  "'2026-12-30 10:00:00','2026-12-30 10:00:00')",
                  ("2d711642b726b04401627ca9fbac32f5c8530fb1903cc4db02258717921a4881",))
        c.commit()
    srv = ent.abrir()
    assert ent.docs()[0].nombre_original == "x.txt" and ent.docs()[0].tipo_documental is None
    assert srv.recuperacion.revisar().correcto
    assert any("antes-de-actualizar" in c.name for c in srv.copias.listar())
