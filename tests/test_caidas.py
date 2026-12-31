"""El proceso muere de verdad a mitad de operación y se comprueba la recuperación."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).parent.parent


def matar_en(ent, accion, modo, punto):
    ent.cerrar()
    r = subprocess.run([sys.executable, str(RAIZ / "tests" / "caida.py"), str(ent.raiz), accion, modo, punto],
                       env={**os.environ, "PYTHONPATH": str(RAIZ)}, capture_output=True, text=True, timeout=60)
    assert r.returncode == 77, r.stdout + r.stderr


@pytest.mark.parametrize("modo,punto,termina", [
    ("renombrando", "registrada", False),
    ("renombrando", "renombrada", True),
    ("copiando", "copiando", False),
    ("copiando", "copiada", False),
    ("copiando", "renombrada", False),
    ("copiando", "publicada", False),
    ("copiando", "original_borrado", True),
])
def test_corte_al_incorporar(ent, modo, punto, termina):
    origen = ent.archivo("doc.txt", "irremplazable")
    destino = ent.destino / "03_SALUD" / "doc.txt"
    matar_en(ent, "incorporar", modo, punto)
    srv = ent.abrir()
    # Exactamente una copia, íntegra, y el índice de acuerdo con el disco.
    assert origen.exists() is not termina
    assert destino.exists() is termina
    assert (destino if termina else origen).read_text() == "irremplazable"
    assert not ent.parciales()
    assert srv.organizador.operaciones()[0].estado == ("COMPLETADA" if termina else "FALLIDA")
    assert len(ent.docs()) == termina
    assert srv.avisos and srv.recuperacion.revisar().correcto
    if not termina:  # se puede repetir con normalidad
        assert not srv.organizador.incorporar([origen], "03_SALUD").errores


@pytest.mark.parametrize("punto,termina", [("copiando", False), ("renombrada", True)])
def test_corte_al_copiar_conserva_siempre_el_original(ent, punto, termina):
    origen = ent.archivo("doc.txt")
    matar_en(ent, "copia", "copiando", punto)
    ent.abrir()
    assert origen.exists() and not ent.parciales()
    assert len(ent.docs()) == termina and ent.srv.recuperacion.revisar().correcto


@pytest.mark.parametrize("punto,estado", [("registrada", "FALLIDA"), ("borrada", "COMPLETADA")])
def test_corte_al_eliminar(ent, punto, estado):
    ent.incorporar()
    ent.srv.organizador.a_papelera([ent.docs()[0].id])
    matar_en(ent, "eliminar", "renombrando", punto)
    ent.abrir()
    assert ent.srv.organizador.operaciones()[0].estado == estado
    assert ent.srv.recuperacion.revisar().correcto


@pytest.mark.parametrize("punto,migrada", [("migracion_copiada", False), ("migracion_confirmada", True)])
def test_corte_al_migrar(ent, punto, migrada):
    ent.incorporar()
    matar_en(ent, "migrar", "renombrando", punto)
    srv = ent.abrir()
    assert srv.biblioteca.raiz == (ent.raiz / "nueva" if migrada else ent.destino)
    assert srv.organizador.operaciones()[0].estado == ("COMPLETADA" if migrada else "FALLIDA")
    assert srv.recuperacion.revisar().correcto
    assert (ent.destino / "08_FINANZAS" / "factura.txt").exists()
