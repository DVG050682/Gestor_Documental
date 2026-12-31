import json
import sqlite3
from contextlib import closing

import pytest
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext

from gestor_documental.database.models import Base
from gestor_documental.errors import Cancelado, ErrorConfiguracion, ErrorGestor
from gestor_documental.organization import migration
from gestor_documental.organization.migration import migrar_biblioteca
from gestor_documental.services import Servicios


def test_copia_y_restauracion(ent):
    ent.incorporar("a.txt")
    copia = ent.srv.copias.crear()
    ent.incorporar("b.txt")
    previa = ent.srv.copias.restaurar(copia)
    assert [d.nombre_original for d in ent.docs()] == ["a.txt"]
    informe = ent.srv.recuperacion.revisar()  # b.txt sigue en disco y se detecta
    assert len(informe.no_registrados) == 1 and not informe.faltantes
    ent.srv.copias.restaurar(previa)
    assert len(ent.docs()) == 2


def test_copia_danada_no_toca_nada(ent):
    ent.incorporar()
    copia = ent.srv.copias.crear()
    original = copia.read_bytes()
    directorio = original.rindex(b"PK\x01\x02")  # antes hay contenido; después, índice del ZIP
    variantes = [original[:len(original) // 2], b""]
    for pos in range(40, directorio, directorio // 60):
        datos = bytearray(original)
        datos[pos] ^= 0xFF
        variantes.append(bytes(datos))
    validas = 0
    for datos in variantes:
        copia.write_bytes(datos)
        try:
            ent.srv.copias._leer(copia)
            validas += 1  # byte irrelevante: el contenido sigue cuadrando con el manifiesto
        except ErrorGestor as e:
            assert "no es válida" in str(e)
    assert validas <= 3
    copia.write_bytes(variantes[0])
    with pytest.raises(ErrorGestor, match="no es válida"):
        ent.srv.copias.restaurar(copia)
    assert len(ent.docs()) == 1


def test_restaurar_no_cambia_la_biblioteca(ent):
    copia = ent.srv.copias.crear()
    migrar_biblioteca(ent.srv, ent.raiz / "nueva")
    ent.srv.copias.restaurar(copia)
    assert ent.reabrir().biblioteca.raiz == ent.raiz / "nueva"


def test_caducidad_y_segunda_ubicacion(ent):
    otra = ent.raiz / "otra"
    otra.mkdir()
    ent.srv.config.copias_automaticas_a_conservar = 2
    ent.srv.config.carpeta_copias = str(otra)
    manual = ent.srv.copias.crear()
    for _ in range(4):
        ent.srv.copias.crear("automatica")
    assert len(ent.srv.copias.listar()) == 3 and manual.exists() and len(list(otra.iterdir())) == 5
    ent.srv.config.carpeta_copias = str(ent.raiz / "no_existe")
    assert ent.srv.copias.crear().exists() and ent.srv.copias.aviso


def test_esquema_coincide_con_los_modelos(ent):
    with ent.srv.bd.motor.connect() as c:
        # El índice de búsqueda (FTS5) no es una tabla corriente: no tiene modelo.
        propias = {"include_object": lambda o, nombre, clase, *_: not (clase == "table" and nombre.startswith("busqueda"))}
        assert compare_metadata(MigrationContext.configure(c, opts=propias), Base.metadata) == []
        assert c.exec_driver_sql("PRAGMA synchronous").scalar() == 2


def test_base_de_version_futura_o_danada(ent):
    ent.cerrar()
    bd = ent.datos / "gestor.db"
    with closing(sqlite3.connect(bd)) as c:
        c.execute("UPDATE alembic_version SET version_num='9999'")
        c.commit()
    with pytest.raises(ErrorGestor, match="más reciente"):
        ent.abrir()
    bd.write_bytes(b"esto no es sqlite" * 500)
    with pytest.raises(ErrorGestor, match="dañada"):
        ent.abrir()
    assert bd.read_bytes().startswith(b"esto no es")


def test_configuracion(ent):
    ruta = ent.datos / "config.json"
    datos = json.loads(ruta.read_text("utf-8"))
    ruta.write_text(json.dumps({**datos, "opcion_futura": 7}), "utf-8")
    ent.reabrir().config.guardar()
    assert json.loads(ruta.read_text("utf-8"))["opcion_futura"] == 7
    ent.cerrar()
    ruta.write_text("{roto", "utf-8")
    with pytest.raises(ErrorConfiguracion):
        ent.abrir()
    assert ruta.read_text("utf-8") == "{roto"


def test_carpetas_solapadas_y_doble_configuracion(ent):
    with pytest.raises(ErrorConfiguracion):
        ent.srv.configurar(ent.origen, ent.raiz / "x")
    with pytest.raises(ErrorConfiguracion):
        ent.srv.cambiar_origen(ent.destino / "03_SALUD")
    for mala in (ent.origen / "dentro", ent.destino / "dentro", ent.datos / "dentro"):
        with pytest.raises(ErrorConfiguracion):
            migrar_biblioteca(ent.srv, mala)


def test_una_sola_instancia(ent):
    with pytest.raises(ErrorGestor, match="ya está abierto"):
        Servicios(ent.datos).iniciar()


def test_migracion(ent):
    alta = ent.incorporar()
    nueva = ent.raiz / "nueva"
    migrar_biblioteca(ent.srv, nueva)
    srv = ent.reabrir()
    assert srv.biblioteca.raiz == nueva and srv.recuperacion.revisar().correcto
    assert (ent.destino / "08_FINANZAS" / "factura.txt").exists()  # la antigua se conserva
    srv.recuperacion.deshacer(alta)  # el historial anterior sigue siendo válido
    assert (ent.origen / "factura.txt").exists()


@pytest.mark.parametrize("fallo", ["cancelar", "corrupcion"])
def test_migracion_fallida_deja_todo_igual(ent, monkeypatch, fallo):
    for i in range(3):
        ent.incorporar(f"{i}.txt", texto=str(i))
    nueva, vistos = ent.raiz / "nueva", []
    if fallo == "corrupcion":
        monkeypatch.setattr(migration, "copiar_a_disco", lambda a, b: b.write_text("basura"))
    with pytest.raises(Cancelado if fallo == "cancelar" else ErrorGestor):
        migrar_biblioteca(ent.srv, nueva, lambda *a: vistos.append(a),
                          lambda: fallo == "cancelar" and len(vistos) == 2)
    assert not nueva.exists() and ent.srv.organizador.operaciones()[0].estado == "FALLIDA"
    assert ent.reabrir().biblioteca.raiz == ent.destino and ent.srv.recuperacion.revisar().correcto
