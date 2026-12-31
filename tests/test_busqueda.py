"""Buscador local, ayuda de la IA, preguntas con fuentes y cronología."""
import sqlite3
from datetime import date, timezone

import pytest
from sqlalchemy import select, text
from test_bandeja import analizar, ia, ver  # noqa: F401
from test_interfaz import v  # noqa: F401

from gestor_documental.ai.ai_provider import ErrorIA
from gestor_documental.database.models import ConsultaIA, Descarte, Documento
from gestor_documental.errors import Cancelado
from gestor_documental.search.natural_language_search import formas, interpretar
from gestor_documental.timeline.timeline_manager import Filtro

HOY = date(2026, 3, 31)
GENTE = [(1, "Mario Vega Soto"), (2, "Mario Gil"), (3, "María Luz Pérez"), (3, "Marilú"), (4, "Ana Ruiz")]


def poner(ent, nombre, carpeta, contenido="", *personas, **datos):
    """Documento ya aprobado, con su ficha."""
    ent.incorporar(nombre, carpeta, contenido or f"contenido de {nombre}")
    with ent.srv.bd.sesion() as s:
        d = max(s.scalars(select(Documento)), key=lambda d: d.id)
        for k, x in datos.items():
            setattr(d, k, date.fromisoformat(x) if k == "fecha_documento" else x)
        ent.srv.personas.vincular(s, d.id, [{"nombre": p, "rol": "titular"} for p in personas])
        return d.id


def biblioteca(ent):
    poner(ent, "nomina_enero.txt", "05_TRABAJO", "Recibo de salarios", "Ana Ruiz", tipo_documental="Nómina", fecha_documento="2026-01-31")
    poner(ent, "nomina_febrero.txt", "05_TRABAJO", "Recibo de salarios feb", "Ana Ruiz", tipo_documental="Nómina", fecha_documento="2026-02-28")
    poner(ent, "luz.txt", "06_VIVIENDA/Suministros", "Importe 48,20 euros. Titular con nómina domiciliada.", "Ana Ruiz",
          tipo_documental="Factura", organismo="Eléctrica Ficticia", asunto="Suministro de electricidad", fecha_documento="2026-03-15")
    poner(ent, "InformeMario.txt", "03_SALUD", "Analítica de sangre: hemoglobina 14", "Mario Vega Soto", tipo_documental="Informe",
          organismo="Hospital Ejemplo", fecha_documento="2025-06-10")
    poner(ent, "papel sin fecha.txt", "03_SALUD", "Vacunación", "Mario Vega Soto", tipo_documental="Certificado")
    ent.srv.buscador.leer_pendientes()


def nombres(b):
    return [r.ficha.nombre for r in b.resultados]


# --- entender la frase ----------------------------------------------------------------
@pytest.mark.parametrize("frase,conceptos,desde,hasta,orden", [
    ("Última cita médica", ["cita", "medica"], None, None, "reciente"),
    ("Todo lo de Mario del último mes", ["Mario"], "2026-02-28", "2026-03-31", "relevancia"),
    ("todas las analíticas de 2025", ["analiticas"], "2025-01-01", "2025-12-31", "relevancia"),
    ("facturas de electricidad entre 2020 y 2022", ["facturas", "electricidad"], "2020-01-01", "2022-12-31", "relevancia"),
    ("recibos de los últimos 3 meses", ["recibos"], "2025-12-31", "2026-03-31", "relevancia"),
    ("nómina de noviembre", ["nomina"], "2025-11-01", "2025-11-30", "relevancia"),
    ("nómina de febrero de 2024", ["nomina"], "2024-02-01", "2024-02-29", "relevancia"),
    ("contratos antes de 2020", ["contratos"], None, "2019-12-31", "relevancia"),
    ("seguros desde 2023", ["seguros"], "2023-01-01", None, "relevancia"),
    ("multas del año pasado", ["multas"], "2025-01-01", "2025-12-31", "relevancia"),
    ("informe del 3 de marzo de 2024", ["informe"], "2024-03-03", "2024-03-03", "relevancia"),
    ("última comunicación del ayuntamiento", ["ayuntamiento"], None, None, "reciente"),
    ("el contrato más antiguo", ["contrato"], None, None, "antiguo"),
    ("todos los documentos", [], None, None, "relevancia"),
    ("30 de febrero de 2024 multa", ["multa"], "2024-02-01", "2024-02-29", "relevancia"),
])
def test_entiende_frases_corrientes(frase, conceptos, desde, hasta, orden):
    r = interpretar(frase, GENTE, HOY)
    assert sorted(c.palabra for c in r.conceptos) == sorted(conceptos)
    assert (r.desde and r.desde.isoformat(), r.hasta and r.hasta.isoformat(), r.orden) == (desde, hasta, orden)


def test_personas_en_la_frase():
    def quien(frase):
        return [c.personas for c in interpretar(frase, GENTE, HOY).conceptos if c.personas]
    assert quien("dni de Mario") == [{1, 2}]  # no se elige: valen los dos
    assert quien("dni de mario vega") == [{1}]
    assert quien("contrato de Marilú y Ana") == [{3}, {4}] or quien("contrato de Marilú y Ana") == [{4}, {3}]
    assert quien("recibo de la luz") == [] and quien("recibo de María Luz") == [{3}]


def test_preguntas_y_plurales():
    assert all(interpretar(f, []).pregunta for f in ("¿cuándo caduca el DNI?", "cuanto pagué de luz", "de quien es el coche"))
    assert not any(interpretar(f, []).pregunta for f in ("última nómina", "contrato de cuando vivía en Cádiz"))
    assert "medico" in formas("médicas") and "luz" in formas("luces") and "analitica" in formas("Analíticas")
    assert "dni" in formas("dni") and "contrato" in formas("contratos")


# --- buscar ---------------------------------------------------------------------------
def test_busqueda_local(ent):
    biblioteca(ent)
    b = ent.srv.buscador
    r = b.buscar("última nómina", HOY)
    # La mención dentro de la factura es más reciente, pero no es una nómina: va detrás.
    assert nombres(r) == ["nomina_febrero.txt", "nomina_enero.txt", "luz.txt"]
    assert [x.completo for x in r.resultados] == [True, True, False]
    assert r.resultados[0].motivo == "tipo: Nómina" and "[nómina]" in r.resultados[2].motivo
    assert nombres(b.buscar("facturas de luz")) == ["luz.txt"]
    assert nombres(b.buscar("recibo de la luz del último mes", HOY)) == ["luz.txt"]
    assert nombres(b.buscar("analíticas de Mario")) == ["InformeMario.txt"]
    assert nombres(b.buscar("médico"))[0] == "InformeMario.txt"  # hospital y salud
    assert nombres(b.buscar("hemoglob")) == ["InformeMario.txt"]  # principio de palabra
    assert len(b.buscar("todo").resultados) == 5 and not b.buscar("zapatos").resultados


def test_lo_que_no_tiene_fecha_se_avisa_y_no_se_inventa(ent):
    biblioteca(ent)
    r = ent.srv.buscador.buscar("cosas de Mario de 2025", HOY)
    assert nombres(r) == ["InformeMario.txt"] and "1 documento coincide, pero no tiene fecha" in r.avisos[0]
    r = ent.srv.buscador.buscar("nómina del ayuntamiento")
    assert "Ningún documento cumple todo" in r.avisos[0] and "no aparece «ayuntamiento»" in r.resultados[0].motivo


@pytest.mark.parametrize("frase", ['"', "a* OR (", "nombre: x", "{tipo} : \"", "NEAR(a b)", "¿?", "' ; DROP TABLE documentos --", "🙂", "-"])
def test_ningun_texto_rompe_el_buscador(ent, frase):
    ent.incorporar("a.txt")
    ent.srv.buscador.buscar(frase)
    assert len(ent.docs()) == 1


def test_el_indice_sigue_a_la_biblioteca(ent):
    i = poner(ent, "a.txt", "08_FINANZAS", "palabra secreta")
    b = ent.srv.buscador
    assert not b.buscar("secreta").resultados and [f.nombre for f in b.sin_leer()] == ["a.txt"]
    assert b.leer_pendientes() == (1, []) and nombres(b.buscar("secreta")) == ["a.txt"] and not b.sin_leer()
    ent.srv.organizador.renombrar(i, "Garaje.txt")
    assert nombres(b.buscar("garaje")) == ["Garaje.txt"]
    ent.srv.bandeja.editar_documento(i, {"tipo_documental": "Escritura", "asunto": "", "organismo": "", "fecha_documento": None,
                                         "personas": [{"nombre": "Eva Sol", "rol": "titular"}]})
    assert nombres(b.buscar("escritura de Eva")) == ["Garaje.txt"]
    ent.srv.organizador.a_papelera([i])
    assert not b.buscar("garaje").resultados
    ent.srv.organizador.restaurar([i])
    with ent.srv.bd.sesion() as s:  # si el índice se pierde, se rehace solo
        s.execute(text("DELETE FROM busqueda"))
    assert nombres(b.buscar("secreta")) == ["Garaje.txt"]
    ent.archivo("roto.docx", "no es un docx")
    ent.srv.organizador.incorporar([ent.origen / "roto.docx"], "08_FINANZAS")
    leidos, problemas = b.leer_pendientes()
    assert leidos == 0 and problemas[0].startswith("roto.docx")
    with pytest.raises(Cancelado):
        b.leer_pendientes(cancelado=lambda: True)


# --- IA -------------------------------------------------------------------------------
def entendido(**kw):
    return {"conceptos": [], "personas": [], "desde": None, "hasta": None, "orden": "relevancia", "pregunta": False, **kw}


def test_la_ia_entiende_y_no_recibe_documentos(ent, ia):  # noqa: F811
    biblioteca(ent)
    (ent.destino / "02_FAMILIA" / "Persona_Privada").mkdir()
    ia.respuesta = entendido(conceptos=[{"palabra": "sueldo", "equivalentes": ["nómina", "", "x"]}], personas=["Ana"], orden="reciente",
                             desde="2026-02-01", hasta="fecha rara")
    r = ent.srv.asistente.buscar("lo que cobré")
    assert nombres(r) == ["nomina_febrero.txt", "luz.txt"] and r.interpretacion.hasta is None
    enviado = ia.mensajes[0]
    assert "lo que cobré" in enviado and "Nómina" in enviado
    for privado in ("48,20", "hemoglobina", "Persona_Privada", "Mario", "InformeMario"):
        assert privado not in enviado
    ent.srv.asistente.buscar("Lo que cobré")
    assert len(ia.mensajes) == 1  # la misma frase no se paga dos veces
    ia.respuesta = {"otra": 1}
    with pytest.raises(ErrorIA):
        ent.srv.asistente.buscar("otra cosa")


def test_responde_con_fuentes_comprobadas(ent, ia):  # noqa: F811
    biblioteca(ent)
    a = ent.srv.asistente
    b = ent.srv.buscador.buscar("cuánto pagué de luz")
    envio = a.preparar("cuánto pagué de luz", b)
    assert [f.nombre for f in envio.fichas] == ["luz.txt"] and "48,20" in envio.mensaje and not ia.mensajes
    ia.respuesta = {"encontrada": True, "respuesta": "48,20 €", "fuentes": [
        {"documento": 1, "cita": "Importe 48,20 euros"}, {"documento": 1, "cita": "esto no está"}, {"documento": 9, "cita": "x"}]}
    r = a.responder(envio)
    assert r.encontrada and [(f.nombre, ok) for f, _, ok in r.fuentes] == [("luz.txt", True), ("luz.txt", False)]
    ia.respuesta = {"encontrada": True, "respuesta": "Me lo invento", "fuentes": []}
    assert not a.responder(envio).encontrada  # sin fuentes no es una respuesta
    with ent.srv.bd.sesion() as s:  # el registro no guarda ni la pregunta ni el contenido
        assert "luz" not in " ".join(str(x) for c in s.scalars(select(ConsultaIA)) for x in vars(c).values())


def test_lo_excluido_no_sale_ni_despues_de_aprobarlo(ent, ia):  # noqa: F811
    ent.archivo("privado.txt", "Diagnóstico muy privado de la clínica")
    ia.respuesta = entendido()
    i = ver(ent)[0].id
    ent.srv.bandeja.marcar([i], "EXCLUIDO")
    ent.srv.bandeja.modificar([i], {"carpeta": "03_SALUD", "tipo_documental": "Informe reservado"})
    assert not ent.srv.bandeja.aprobar([i]).errores
    ent.srv.config.ia_exclusiones = "testamento"
    poner(ent, "t.txt", "03_SALUD", "Testamento e informe de la clínica", tipo_documental="Informe")
    poner(ent, "normal.txt", "03_SALUD", "Informe de la clínica", tipo_documental="Informe")
    ent.srv.buscador.leer_pendientes()
    envio = ent.srv.asistente.preparar("qué dice", ent.srv.buscador.buscar("informe clínica"))
    assert [f.nombre for f in envio.fichas] == ["normal.txt"] and envio.excluidos == 2
    assert "privado" not in envio.mensaje and "Testamento" not in envio.mensaje
    assert ent.srv.relaciones.previsto_ia()[:2] == (1, 2)
    ent.srv.asistente.buscar("algo")
    assert "Informe" in ia.mensajes[0] and "reservado" not in ia.mensajes[0]


def test_textos_largos_envian_la_parte_que_interesa(ent, ia):  # noqa: F811
    poner(ent, "largo.txt", "08_FINANZAS", "relleno " * 9000 + "La franquicia es de 300 euros. " + "relleno " * 9000,
          tipo_documental="Póliza")
    ent.srv.buscador.leer_pendientes()
    envio = ent.srv.asistente.preparar("de cuánto es la franquicia", ent.srv.buscador.buscar("franquicia"))
    assert "300 euros" in envio.mensaje and len(envio.mensaje) < ent.srv.config.ia_max_caracteres + 1000


# --- cronología -----------------------------------------------------------------------
def test_cronologia(ent):
    biblioteca(ent)
    c = ent.srv.cronologia
    anios, sin = c.consultar()
    assert [(a, [f.nombre for f in l]) for a, l in anios] == [
        (2026, ["luz.txt", "nomina_febrero.txt", "nomina_enero.txt"]), (2025, ["InformeMario.txt"])]
    assert [f.nombre for f in sin] == ["papel sin fecha.txt"]  # aparte, nunca con la fecha del archivo
    assert c.consultar(recientes_primero=False)[0][0][0] == 2025
    mario = next(p for n, p in c.opciones()["personas"] if n.startswith("Mario"))
    anios, sin = c.consultar(Filtro(persona=mario))
    assert len(anios) == 1 and len(sin) == 1
    anios, sin = c.consultar(Filtro(desde=date(2026, 2, 1), hasta=date(2026, 2, 28)))
    assert [f.nombre for f in anios[0][1]] == ["nomina_febrero.txt"] and not sin
    assert c.consultar(Filtro(categoria="06_VIVIENDA", tipo="factura", organismo="electrica", asunto="suministro"))[0][0][0] == 2026
    assert c.consultar(Filtro(asunto="nada parecido")) == ([], [])


# --- actualización y pantallas --------------------------------------------------------
def test_actualizar_desde_la_fase_3(ent):
    ent.archivo("privado.txt", "privado")
    ent.srv.bandeja.marcar([ver(ent)[0].id], "EXCLUIDO")
    i = poner(ent, "a.txt", "08_FINANZAS", tipo_documental="Factura")
    ent.cerrar()
    with sqlite3.connect(ent.datos / "gestor.db") as c:
        for t in ("vencimientos_revisados", "alertas", "busqueda", "revisiones_ia", "relaciones"):
            c.execute(f"DROP TABLE {t}")
        c.execute("DELETE FROM descartes")
        c.execute("UPDATE alembic_version SET version_num='0003'")
    c.close()
    ent.abrir()
    assert nombres(ent.srv.buscador.buscar("factura")) == ["a.txt"] and ent.docs()[0].id == i
    with ent.srv.bd.sesion() as s:
        assert s.scalar(select(Descarte.clave)).startswith("no_ia|") and s.scalar(select(Descarte)).creado


def test_pagina_buscador(ent, v, ia):  # noqa: F811
    biblioteca(ent)
    poner(ent, "nuevo.txt", "08_FINANZAS", "texto por leer")
    p = v.ir("Buscador inteligente")
    assert "1 documento pendiente" in p.b_leer.text() and not p.b_leer.isHidden()
    p._leer()
    v.esperar()
    assert p.b_leer.isHidden()
    p.frase.setText("cuánto pagué de luz")
    p._buscar()
    v.esperar()
    assert p.tabla.rowCount() == 1 and "Parece una pregunta" in p.entendido.text() and not ia.mensajes
    ia.respuesta = lambda m: ({"encontrada": True, "respuesta": "Pagaste 48,20 €.", "fuentes": [
        {"documento": 1, "cita": "Importe 48,20 euros"}]} if "PREGUNTA:" in m else
        entendido(conceptos=[{"palabra": "luz", "equivalentes": ["electricidad"]}], pregunta=True))
    p._con_ia()
    v.esperar()
    v.esperar()
    assert "luz.txt" in ent.avisos[-1] and "se enviará a la IA el texto" in ent.avisos[-1]
    textos = [w.text() for w in p.marco.findChildren(type(p.estado))]
    assert "Pagaste 48,20 €." in textos and "«Importe 48,20 euros»" in textos and not p.marco.isHidden()
    p.tabla.selectRow(0)
    assert "06_VIVIENDA/Suministros/luz.txt" in p.estado.text()
    p.frase.setText("zapatos")
    p._buscar()
    v.esperar()
    assert "No se ha encontrado nada" in p.estado.text() and p.marco.isHidden()


def test_pagina_cronologia(ent, v):  # noqa: F811
    biblioteca(ent)
    p = v.ir("Cronología")
    assert p.arbol.topLevelItemCount() == 3 and "Sin fecha" in p.arbol.topLevelItem(2).text(0)
    d = ent.docs()[0].incorporado.replace(tzinfo=timezone.utc).astimezone()
    assert p.arbol.topLevelItem(0).child(0).text(5) == f"{d:%d/%m/%Y}"  # el día de aquí, no el universal
    p.persona.setCurrentIndex(p.persona.findText("Ana Ruiz"))
    p._listar()
    assert p.arbol.topLevelItemCount() == 1 and p.arbol.topLevelItem(0).childCount() == 3
    p.desde.setText("01/02/2026")
    p.hasta.setText("2026-99")
    p._listar()
    assert p.arbol.topLevelItem(0).childCount() == 2 and "«Hasta» no es una fecha válida" in p.estado.text()
    p._limpiar()
    p.desde.setText("2025")
    p.hasta.setText("2025")
    p._listar()
    assert p.arbol.topLevelItem(0).text(0).startswith("2025")
    p._limpiar()
    p.antiguos.setChecked(True)
    assert p.arbol.topLevelItem(0).text(0).startswith("2025") and p.arbol.topLevelItemCount() == 3
