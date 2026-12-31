"""Instalación, actualizaciones y privacidad del programa que se entrega."""
import io
import json
import logging
import re
import sqlite3
import sys
import urllib.error
from pathlib import Path

import pytest

import main
from gestor_documental import __version__, updates
from gestor_documental.errors import ErrorGestor
from gestor_documental.interface import settings_window
from test_bandeja import ia  # noqa: F401
from test_interfaz import v  # noqa: F401

RAIZ = Path(main.__file__).parent


@pytest.fixture
def respuesta(monkeypatch):
    """Sustituye la conexión: las pruebas no salen a Internet."""
    pedidas = []

    def poner(contenido):
        def abrir(solicitud, timeout):
            pedidas.append(solicitud)
            if isinstance(contenido, Exception):
                raise contenido
            return io.BytesIO(contenido)
        monkeypatch.setattr(updates.urllib.request, "urlopen", abrir)
        return pedidas
    return poner


def publicada(etiqueta):
    return json.dumps({"tag_name": etiqueta, "html_url": "https://malo.example/x.exe"}).encode()


@pytest.mark.parametrize("etiqueta, nueva", [("v1.10.0.0", "1.10.0.0"), ("v2.0", "2.0.0.0"), ("v1.2.0.0", None), ("v1.1.9.9", None)])
def test_compara_versiones(respuesta, etiqueta, nueva):
    pedidas = respuesta(publicada(etiqueta))
    assert updates.buscar("1.2.0.0") == nueva
    # Lo único que sale es la pregunta: ni datos ni identificadores.
    assert pedidas[0].full_url == updates.CONSULTA and pedidas[0].data is None
    assert set(pedidas[0].headers) == {"User-agent", "Accept"} and pedidas[0].headers["User-agent"] == "GestorDocumental"


def test_sin_versiones_publicadas_o_sin_conexion(respuesta):
    respuesta(urllib.error.HTTPError(updates.CONSULTA, 404, "", {}, None))
    assert updates.buscar() is None
    for fallo in (urllib.error.HTTPError(updates.CONSULTA, 503, "", {}, None), urllib.error.URLError("sin red"), TimeoutError(),
                  b"<html>", b"[]", b'{"tag_name": "v1.2; borrar"}', b'{"tag_name": null}'):
        respuesta(fallo)
        with pytest.raises(ErrorGestor, match="versión nueva"):
            updates.buscar()


def test_solo_se_consulta_al_pulsar_y_abre_siempre_la_pagina_oficial(ent, v, respuesta, monkeypatch):  # noqa: F811
    pedidas, abiertas, preguntas = respuesta(publicada("v99.0.0.0")), [], []
    monkeypatch.setattr(settings_window.QDesktopServices, "openUrl", lambda u: abiertas.append(u.toString()))
    monkeypatch.setattr(settings_window, "confirmar", lambda p, texto, titulo="": preguntas.append(texto) or len(preguntas) > 1)
    p = v.ir("Configuración")
    assert not pedidas
    p._actualizaciones()
    v.esperar()
    assert "99.0.0.0" in preguntas[0] and __version__ in preguntas[0] and not abiertas
    p._actualizaciones()
    v.esperar()
    assert abiertas == [updates.DESCARGA]


def test_primera_vez_en_el_idioma_de_windows(ent, tmp_path):
    nada = tmp_path / "config.json"
    assert main.idioma_inicial(nada, "zh_CN") == "zh" and main.idioma_inicial(nada, "en_GB") == "en"
    assert main.poner_idioma(main.idioma_inicial(nada, "fr_FR")) == "es"
    ent.srv.config.guardar()
    assert main.idioma_inicial(ent.datos / "config.json", "zh_CN") == "es"  # manda lo que eligió el usuario


def test_la_biblioteca_no_puede_estar_donde_el_programa(ent, tmp_path, monkeypatch):
    instalado = tmp_path / "Programs" / "Gestor documental"
    instalado.mkdir(parents=True)
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(instalado / "GestorDocumental.exe"))
    with pytest.raises(ErrorGestor, match="instalado el programa"):
        ent.srv.validar_carpetas(ent.origen, instalado / "Biblioteca")


def test_instalador_y_programa_usan_los_mismos_nombres():
    from gestor_documental.alerts import notification_manager as avisos
    guion = (RAIZ / "instalador" / "instalador.iss").read_text("utf8")
    codigo = Path(main.__file__).read_text("utf8")
    for nombre in ("GestorDocumentalInteligente", ):
        assert f"AppMutex={nombre}" in guion and f'CreateMutexW(None, False, "{nombre}")' in codigo
        assert guion.count(f'AppUserModelID: "{nombre}"') == 2 and f'AppUserModelID("{nombre}")' in codigo
    assert f"'{avisos.VALOR}'" in guion and f"'{avisos.CLAVE}'" in guion
    # Este identificador no puede cambiar: Windows creería que es otro programa.
    assert "AppId={{6E2C1B0A-7E57-4B7B-9C55-4F0D3A1C8D21}" in guion
    # Ni al actualizar ni al desinstalar se borra nada del usuario: solo piezas del programa y su copia de los archivos de OCR.
    borrados = re.findall(r'^Type: (\w+); Name: "(.*)"$', guion, re.M)
    assert len(borrados) == len(re.findall(r'^Type:', guion, re.M))
    assert borrados == [("filesandordirs", "{app}\\_internal"), ("filesandordirs", "{app}\\licencias"),
                        ("filesandordirs", "{commonappdata}\\GestorDocumental\\tessdata"),
                        ("dirifempty", "{commonappdata}\\GestorDocumental")] and "DelTree" not in guion
    for archivo in ("README.md", "docs/MANUAL.html", "docs/MANUAL.en.html", "docs/MANUAL.zh.html"):
        assert __version__ in (RAIZ / archivo).read_text("utf8"), archivo


def test_el_registro_no_delata_nada(ent, ia):  # noqa: F811
    """Ni nombres, ni personas, ni contenido, ni claves en el registro técnico, ni siquiera cuando algo falla."""
    from gestor_documental.security.credentials_manager import guardar_clave
    guardar_clave("anthropic", "sk-secreta-123")
    secretos = ("Zenobia", "embargo", "ficha_privada", "sk-secreta-123")
    archivo = ent.archivo("ficha_privada_Zenobia.txt", "embargo de Zenobia")
    (ent.origen / "ficha_privada_rota.pdf").write_bytes(b"embargo de Zenobia")
    srv = ent.srv
    ids = [e.id for e in srv.bandeja.sincronizar().entradas]
    srv.bandeja.analizar(ids)
    doc = srv.organizador.incorporar([archivo], "02_FAMILIA/Zenobia", copiar=True).correctas[0]
    srv.organizador.incorporar([ent.origen / "no_existe_ficha_privada.pdf"], "03_SALUD")
    srv.duplicados.buscar()
    srv.buscador.leer_pendientes()
    srv.buscador.buscar("embargo de Zenobia")
    srv.alertas.detectar()
    srv.recuperacion.deshacer(doc)
    logging.getLogger("gestor_documental").info("fin")
    registro = "".join(p.read_text("utf8") for p in (ent.datos / "logs").iterdir())
    assert "fin" in registro
    for secreto in secretos:
        assert secreto.lower() not in registro.lower(), secreto
    # La clave no está en ningún archivo del programa.
    ent.cerrar()
    for p in ent.datos.rglob("*"):
        assert not p.is_file() or b"sk-secreta-123" not in p.read_bytes(), p


def test_la_base_no_necesita_el_programa(ent):
    """El índice es SQLite normal y los documentos, archivos normales."""
    ent.incorporar("nota.txt", "03_SALUD", "hola")
    ent.cerrar()
    c = sqlite3.connect(ent.datos / "gestor.db")
    assert c.execute("select count(*) from documentos").fetchone() == (1,)
    c.close()
    assert (ent.destino / "03_SALUD" / "nota.txt").read_text("utf8") == "hola"
