import pytest

from gestor_documental.errors import Cancelado, ErrorOperacion


def test_papelera_restaurar_y_eliminar(ent):
    ent.incorporar()
    org, doc = ent.srv.organizador, ent.docs()[0]
    final = ent.destino / "08_FINANZAS" / "factura.txt"
    with pytest.raises(ErrorOperacion, match="papelera"):
        ent.srv.tx.eliminar(doc.id, "ELIMINAR")
    org.a_papelera([doc.id])
    assert not final.exists() and not ent.docs() and len(ent.docs("PAPELERA")) == 1
    final.write_text("otro ocupa el sitio")
    assert not org.restaurar([doc.id]).errores
    assert ent.docs()[0].ruta == "bib://08_FINANZAS/factura (2).txt"
    assert final.read_text() == "otro ocupa el sitio"
    org.a_papelera([doc.id])
    en_papelera = ent.srv.biblioteca.fisica(ent.docs("PAPELERA")[0].ruta)
    with pytest.raises(ErrorOperacion, match="ELIMINAR"):
        ent.srv.tx.eliminar(doc.id, "si")
    assert en_papelera.exists()
    ent.srv.tx.eliminar(doc.id, "ELIMINAR")
    assert not en_papelera.exists() and len(ent.docs("ELIMINADO")) == 1


def test_deshacer_en_cadena(ent):
    alta = ent.incorporar()
    doc = ent.docs()[0]
    mov = ent.srv.organizador.mover([doc.id], "06_VIVIENDA/Luz").correctas[0]
    rec = ent.srv.recuperacion
    with pytest.raises(ErrorOperacion, match="posterior"):
        rec.deshacer(alta)
    rec.deshacer(mov)
    assert ent.docs()[0].ruta == "bib://08_FINANZAS/factura.txt"
    with pytest.raises(ErrorOperacion):
        rec.deshacer(mov)
    rec.deshacer(alta)
    assert (ent.origen / "factura.txt").read_text() == "contenido ficticio"
    assert not ent.docs() and ent.op(alta).estado == ent.op(mov).estado == "REVERTIDA"


def test_deshacer_copia_va_a_la_papelera(ent):
    ent.srv.recuperacion.deshacer(ent.incorporar(copiar=True))
    assert (ent.origen / "factura.txt").exists() and len(ent.docs("PAPELERA")) == 1


def test_deshacer_con_origen_ocupado_no_sobrescribe(ent):
    alta = ent.incorporar()
    ent.archivo(texto="nuevo")
    with pytest.raises(ErrorOperacion, match="Ya existe"):
        ent.srv.recuperacion.deshacer(alta)
    assert (ent.origen / "factura.txt").read_text() == "nuevo" and len(ent.docs()) == 1
    (ent.origen / "factura.txt").unlink()
    ent.srv.recuperacion.deshacer(alta)


def test_deshacer_documento_editado_pide_confirmacion(ent):
    alta = ent.incorporar()
    (ent.destino / "08_FINANZAS" / "factura.txt").write_text("editado")
    with pytest.raises(ErrorOperacion, match="modificado"):
        ent.srv.recuperacion.deshacer(alta)
    ent.srv.recuperacion.deshacer(alta, aceptar_modificado=True)
    assert (ent.origen / "factura.txt").read_text() == "editado"


def test_deshacer_lote(ent):
    archivos = [ent.archivo(f"{i}.txt", str(i)) for i in range(5)]
    r = ent.srv.organizador.incorporar(archivos, "05_TRABAJO")
    vuelta = ent.srv.recuperacion.deshacer_lote(ent.op(r.correctas[0]).lote_id)
    assert len(vuelta.correctas) == 5 and not vuelta.errores
    assert [f.read_text() for f in archivos] == list("01234")


def test_integridad_y_ajuste_del_indice(ent):
    for n in "abcd":
        ent.incorporar(f"{n}.txt", texto=n)
    base = ent.destino / "08_FINANZAS"
    (base / "a.txt").unlink()
    (base / "b.txt").write_text("cambiado")
    (base / "c.txt").rename(ent.destino / "03_SALUD" / "c renombrado.txt")
    (base / "nuevo.txt").write_text("nuevo")
    rec = ent.srv.recuperacion
    i = rec.revisar()
    assert [len(x) for x in (i.faltantes, i.modificados, i.reubicados, i.no_registrados)] == [1, 1, 1, 1]
    assert rec.reconstruir_indice(i) == 3  # alta, reubicación y ausencia
    i = rec.revisar()  # lo perdido y lo cambiado se siguen señalando
    assert [len(x) for x in (i.faltantes, i.modificados, i.reubicados, i.no_registrados)] == [1, 1, 0, 0]
    rec.reconstruir_indice(i, aceptar_modificados=True)
    assert not rec.revisar().modificados
    with pytest.raises(Cancelado):
        rec.revisar(cancelado=lambda: True)


def test_reconstruir_todo_sin_base_de_datos(ent):
    ent.incorporar("a.txt", texto="a")
    ent.incorporar("b.txt", texto="b")
    ent.srv.organizador.a_papelera([d.id for d in ent.docs() if d.nombre_original == "b.txt"])
    ent.cerrar()
    ent.datos.rename(ent.raiz / "datos_perdidos")
    srv = ent.abrir()  # adopta la biblioteca existente
    srv.recuperacion.reconstruir_indice(srv.recuperacion.revisar())
    assert [d.nombre_original for d in ent.docs()] == ["a.txt"]
    borrado = ent.docs("PAPELERA")[0]
    assert not srv.organizador.restaurar([borrado.id]).errores
    assert (ent.destino / "99_PENDIENTE_REVISION" / "b.txt").read_text() == "b"


def test_operacion_pendiente_con_disco_desconectado_se_aplaza(ent):
    ent.srv.organizador.incorporar([ent.archivo()], "03_SALUD/x")
    op = ent.srv.organizador.operaciones()[0]
    with ent.srv.bd.sesion() as s:
        s.get(type(op), op.id).estado = "REGISTRADA"
    ent.cerrar()
    ent.destino.rename(ent.raiz / "fuera")
    srv = ent.abrir()
    assert srv.organizador.operaciones()[0].estado == "REGISTRADA" and len(srv.avisos) == 2
    ent.cerrar()
    (ent.raiz / "fuera").rename(ent.destino)
    ent.abrir()
    assert ent.srv.organizador.operaciones()[0].estado == "COMPLETADA"
