import os
import stat

import pytest

from gestor_documental.errors import BibliotecaNoDisponible, ErrorOperacion
from gestor_documental.organization import files
from gestor_documental.security import transaction_manager as tm


@pytest.fixture(params=[False, True], ids=["mismo_disco", "otro_disco"])
def modo(ent, request):
    ent.srv.tx.forzar_copia = request.param
    return ent


def test_incorporar_registra_y_verifica(modo):
    op = modo.op(modo.incorporar())
    final = modo.destino / "08_FINANZAS" / "factura.txt"
    assert final.read_text() == "contenido ficticio" and not (modo.origen / "factura.txt").exists()
    assert (op.estado, op.tipo, op.destino) == ("COMPLETADA", "INCORPORACION", "bib://08_FINANZAS/factura.txt")
    assert op.sha256 == files.hash_archivo(final) == modo.docs()[0].sha256
    assert op.origen == str(modo.origen / "factura.txt") and op.lote_id


def test_nunca_sobrescribe(modo):
    modo.incorporar(texto="primero")
    modo.incorporar(texto="segundo")
    carpeta = modo.destino / "08_FINANZAS"
    assert (carpeta / "factura.txt").read_text() == "primero"
    assert (carpeta / "factura (2).txt").read_text() == "segundo"
    with pytest.raises(ErrorOperacion, match="Ya existe"):
        modo.srv.tx.ejecutar("INCORPORACION", modo.archivo("x.txt"), carpeta / "factura.txt")
    assert (modo.origen / "x.txt").exists() and (carpeta / "factura.txt").read_text() == "primero"


def test_archivo_que_aparece_en_destino_en_el_ultimo_momento(modo):
    """Otro programa crea el destino justo antes del renombrado: se respeta."""
    destino = modo.destino / "08_FINANZAS" / "x.txt"
    original = files.os.rename

    def rename(a, b):
        destino.write_text("ajeno")
        original(a, b)
    files.os.rename = rename
    try:
        with pytest.raises(ErrorOperacion):
            modo.srv.tx.ejecutar("INCORPORACION", modo.archivo("x.txt", "mio"), destino)
    finally:
        files.os.rename = original
    assert destino.read_text() == "ajeno"
    assert (modo.origen / "x.txt").read_text() == "mio" and not modo.parciales()


def test_destino_ajeno_con_el_mismo_contenido_no_se_borra(ent):
    ent.srv.tx.forzar_copia = True
    destino = ent.destino / "08_FINANZAS" / "x.txt"
    ent.srv.tx._punto = lambda n: destino.write_text("igual") if n == "copiada" else None
    with pytest.raises(ErrorOperacion):
        ent.srv.tx.ejecutar("INCORPORACION", ent.archivo("x.txt", "igual"), destino)
    assert destino.exists() and (ent.origen / "x.txt").exists() and not ent.parciales()


def test_copia_corrupta_no_borra_el_original(ent, monkeypatch):
    ent.srv.tx.forzar_copia = True
    real = tm.copiar_a_disco

    def corrupta(a, b):
        real(a, b)
        b.write_text("basura")
    monkeypatch.setattr(tm, "copiar_a_disco", corrupta)
    r = ent.srv.organizador.incorporar([ent.archivo()], "08_FINANZAS")
    assert r.errores and (ent.origen / "factura.txt").read_text() == "contenido ficticio"
    assert not ent.parciales() and not ent.docs()


def test_original_editado_a_mitad_se_conserva(ent):
    ent.srv.tx.forzar_copia = True
    f = ent.archivo()
    ent.srv.tx._punto = lambda n: f.write_text("version nueva y mas larga") if n == "publicada" else None
    assert ent.srv.organizador.incorporar([f], "08_FINANZAS").errores
    assert f.read_text() == "version nueva y mas larga"
    assert ent.srv.organizador.operaciones()[0].estado == "REVISION"


def test_archivo_abierto_por_otro_programa(modo):
    f = modo.archivo()
    with open(f):  # en Windows esto impide mover y borrar
        r = modo.srv.organizador.incorporar([f], "08_FINANZAS")
    assert r.errores and f.exists() and not modo.docs()
    assert modo.srv.recuperacion.revisar().correcto


def test_solo_lectura(modo):
    f = modo.archivo()
    f.chmod(stat.S_IREAD)
    assert not modo.srv.organizador.incorporar([f], "08_FINANZAS").errores
    final = modo.destino / "08_FINANZAS" / "factura.txt"
    assert not f.exists() and not os.access(final, os.W_OK)


def test_fallo_del_registro_tras_mover(ent):
    """Si el movimiento terminó pero falló la anotación, el disco decide."""
    real, llamadas = ent.srv.tx._cerrar, []

    def cerrar(*a):
        llamadas.append(a)
        if len(llamadas) == 1:
            raise OSError("disco lleno")
        return real(*a)
    ent.srv.tx._cerrar = cerrar
    assert ent.op(ent.incorporar()).estado == "COMPLETADA" and len(ent.docs()) == 1


def test_un_fallo_no_detiene_el_lote(ent):
    r = ent.srv.organizador.incorporar([ent.archivo("a.txt"), ent.origen / "no.txt", ent.archivo("b.txt")],
                                       "03_SALUD")
    assert len(r.correctas) == 2 and len(r.errores) == 1


@pytest.mark.parametrize("carpeta", ["../fuera", "a/../../b", ".gestor_documental/papelera", "C:/Windows", "", "CON"])
def test_carpetas_no_permitidas(ent, carpeta):
    with pytest.raises(ErrorOperacion):
        ent.srv.organizador.incorporar([ent.archivo()], carpeta)
    assert (ent.origen / "factura.txt").exists()


def test_biblioteca_desconectada_o_suplantada(ent):
    ent.incorporar()
    f = ent.archivo("otra.txt")
    ent.destino.rename(ent.raiz / "desenchufada")
    for _ in range(2):
        with pytest.raises(BibliotecaNoDisponible):
            ent.srv.tx.ejecutar("INCORPORACION", f, ent.destino / "otra.txt")
        with pytest.raises(BibliotecaNoDisponible):
            ent.srv.recuperacion.revisar()
        ent.destino.mkdir(exist_ok=True)  # segunda vuelta: carpeta vacía en su lugar
    assert f.exists() and len(ent.docs()) == 1


def test_renombrar(ent):
    ent.incorporar()
    doc = ent.docs()[0]
    ent.srv.organizador.renombrar(doc.id, "Luz enero.txt")
    assert (ent.destino / "08_FINANZAS" / "Luz enero.txt").exists()
    for malo in ("a/b.txt", "CON.txt", "x.exe", "fin. "):
        with pytest.raises(ErrorOperacion):
            ent.srv.organizador.renombrar(doc.id, malo)
