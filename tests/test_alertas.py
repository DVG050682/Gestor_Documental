"""Vencimientos: detección, decisiones, avisos y pantallas. Personas y números ficticios."""
import sqlite3
from datetime import date, timedelta

import pytest
from PySide6.QtWidgets import QSystemTrayIcon

from gestor_documental.alerts import notification_manager as avisos_windows
from gestor_documental.alerts.alert_manager import leer_antelacion
from gestor_documental.alerts.expiration_detector import detectar, fechas, sumar
from gestor_documental.documents.statistics import gasto_ia, repartir
from gestor_documental.errors import Cancelado, ErrorGestor
from gestor_documental.interface import alerts_window
from gestor_documental.interface.alerts_window import DialogoAlerta
from tests.test_bandeja import ia  # noqa: F401
from tests.test_busqueda import nombres, poner
from tests.test_interfaz import v  # noqa: F401

HOY = date(2026, 6, 1)


def cifra(campo):
    valor = sum((int(c) if c.isdigit() else 0 if c == "<" else ord(c) - 55) * (7, 3, 1)[i % 3] for i, c in enumerate(campo))
    return str(valor % 10)


def mrz_dni(caducidad="300131", nacimiento="900101", soporte="BAA000589", numero="99999999R"):
    uno = f"IDESP{soporte}{cifra(soporte)}{numero}".ljust(30, "<")
    dos = f"{nacimiento}{cifra(nacimiento)}F{caducidad}{cifra(caducidad)}ESP".ljust(29, "<")
    dos += cifra(uno[5:30] + dos[0:7] + dos[8:15] + dos[18:29])
    return f"{uno}\n{dos}\n{'RUIZ<GIL<<ANA'.ljust(30, '<')}"


def en(dias):
    return date.today() + timedelta(days=dias)


# --- detector -------------------------------------------------------------------------
def test_mrz_con_digitos_de_control():
    v1, = detectar(mrz_dni(), "OCR_GIRO", "DNI", "", None, HOY)
    assert v1.fecha == date(2030, 1, 31) and v1.segura and v1.clave.startswith("mrz|")
    # Un dígito mal leído no puede dar una fecha segura.
    malo = mrz_dni().replace("300131", "300181")
    assert not any(x.segura for x in detectar(malo, "OCR_GIRO", "DNI", "", None, HOY))


@pytest.mark.parametrize("texto, tipo, fecha, segura", [
    ("La póliza vence el 15/09/2026.", "Póliza de seguro", date(2026, 9, 15), True),
    ("Próxima inspección técnica (ITV): 3 de marzo de 2027", "Ficha ITV", date(2027, 3, 3), True),
    ("Válido hasta: 31-12-2027", "Certificado", date(2027, 12, 31), True),
])
def test_frases_claras(texto, tipo, fecha, segura):
    halladas = detectar(texto, "texto", tipo, "", date(2026, 1, 1), HOY)
    assert [x.fecha for x in halladas] == [fecha] and halladas[0].segura == segura
    assert not any(x.segura for x in detectar(texto, "OCR_GIRO", tipo, "", date(2026, 1, 1), HOY))  # de una foto, siempre a revisar


@pytest.mark.parametrize("texto", [
    "Factura emitida el 15/09/2026. Total 40 euros.", "Fecha de nacimiento: 01/02/1990", "Fecha de expedición 31/12/2027",
    "Vence el 31/02/2027", "Referencia 15092026", ""])
def test_no_inventa_fechas(texto):
    assert not detectar(texto, "texto", "Factura", "", date(2026, 1, 1), HOY)


def test_plazo_calculado_se_avisa_como_dudoso():
    x, = detectar("Dispone de un plazo de dos meses para presentar alegaciones.", "texto", "Notificación", "", date(2026, 5, 10), HOY)
    assert x.fecha == date(2026, 7, 10) and not x.segura and "CALCULADA" in x.motivo
    assert not detectar("Dispone de un plazo de dos meses para presentar alegaciones.", "texto", "Notificación", "", None, HOY)


def test_sumar():
    assert sumar(date(2026, 1, 31), 1, "meses") == date(2026, 2, 28) and sumar(date(2024, 2, 29), 1, "años") == date(2025, 2, 28)
    assert sumar(date(2026, 6, 5), 2, "días", habiles=True) == date(2026, 6, 9)  # viernes → martes
    assert [f for f in fechas("99/99/2026 y 30/02/2026")] == []


# --- gestor ---------------------------------------------------------------------------
def dos_fotos(ent):
    a = poner(ent, "dni delante.txt", "01_PERSONAL", mrz_dni(f"{en(20):%y%m%d}"), "Ana Ruiz", tipo_documental="DNI")
    b = poner(ent, "dni otra vez.txt", "01_PERSONAL", mrz_dni(f"{en(20):%y%m%d}") + "\nescaneado", "Ana Ruiz", tipo_documental="DNI")
    ent.srv.buscador.leer_pendientes()
    return a, b


def test_dos_fotos_un_solo_aviso_que_nace_pendiente(ent):
    dos_fotos(ent)
    g = ent.srv.alertas
    assert g.detectar() == 1 and g.detectar() == 0
    a, = g.listar()
    assert (a.estado, a.persona, a.fecha, a.dias()) == ("PENDIENTE", "Ana Ruiz", en(20), 20)
    assert not g.por_avisar() and g.resumen() == {"vencidas": 0, "proximas": 0, "por_confirmar": 1}
    assert "(por confirmar)" in g.de_documento(a.ficha.id)
    g.cancelar([a.id])
    ent.srv.bandeja.editar_documento(a.ficha.id, {**ent.srv.bandeja.datos_documento(a.ficha.id), "asunto": "Otro"})
    assert g.detectar() == 0 and not g.listar()  # lo cancelado no vuelve ni con otra foto ni al corregir la ficha
    g.reabrir([a.id])
    assert len(g.listar()) == 1


def test_foto_dudosa_se_aclara_con_la_buena(ent):
    texto = f"DOCUMENTO NACIONAL DE IDENTIDAD\nVálido hasta {en(20):%d/%m/%Y}"
    poner(ent, "foto.txt", "01_PERSONAL", texto, "Ana Ruiz", tipo_documental="DNI")
    ent.srv.buscador.leer_pendientes()
    with sqlite3.connect(ent.datos / "gestor.db") as c:
        c.execute("UPDATE textos SET metodo='OCR_GIRO'")
    c.close()
    g = ent.srv.alertas
    assert g.detectar() == 1 and not g.listar()[0].segura
    poner(ent, "reverso.txt", "01_PERSONAL", mrz_dni(f"{en(20):%y%m%d}"), "Ana Ruiz", tipo_documental="DNI")
    poner(ent, "de luis.txt", "01_PERSONAL", mrz_dni(f"{en(20):%y%m%d}", soporte="BAA000999", numero="00000000T"), "Luis Gil",
          tipo_documental="DNI")
    ent.srv.buscador.leer_pendientes()
    assert g.detectar() == 1 and all(a.segura for a in g.listar())  # el de otra persona es otro aviso
    assert {a.persona for a in g.listar()} == {"Ana Ruiz", "Luis Gil"}


def test_identidad_sin_fecha(ent):
    poner(ent, "ilegible.txt", "01_PERSONAL", "borroso", "Ana Ruiz", tipo_documental="Pasaporte")
    poner(ent, "cita.txt", "01_PERSONAL", "cita", "Ana Ruiz", tipo_documental="Solicitud de pasaporte")
    ent.srv.buscador.leer_pendientes()
    g = ent.srv.alertas
    g.detectar()
    f, = g.identidad_sin_fecha()
    assert f.nombre == "ilegible.txt"
    g.guardar(None, fecha=en(400), concepto="Caducidad de pasaporte", documento_id=f.id)
    assert not g.identidad_sin_fecha() and g.listar()[0].estado == "CONFIRMADA"


def test_version_renovada_no_se_propone(ent):
    viejo = poner(ent, "viejo.txt", "01_PERSONAL", mrz_dni(f"{en(-30):%y%m%d}"), "Ana Ruiz", tipo_documental="DNI")
    nuevo = poner(ent, "nuevo.txt", "01_PERSONAL", mrz_dni(f"{en(3000):%y%m%d}", soporte="BAA000999"), "Ana Ruiz", tipo_documental="DNI")
    ent.srv.buscador.leer_pendientes()
    ent.srv.relaciones.vincular(viejo, nuevo, "VERSION")
    ent.srv.alertas.detectar()
    assert [a.ficha.nombre for a in ent.srv.alertas.listar()] == ["nuevo.txt"]


def test_avisos_por_niveles_y_repeticion(ent):
    g, vence = ent.srv.alertas, date(2026, 9, 30)
    i = g.guardar(None, fecha=vence, concepto=" Seguro  del coche ", repetir_meses=12)

    def toca(dias):
        hoy = vence - timedelta(days=dias)
        lista = g.por_avisar(hoy)
        g.avisadas(lista, hoy)
        return bool(lista)
    # 61: aún no; 58: el de 60 días aunque ese día no se abriera; 57: ya avisado…
    assert [toca(d) for d in (61, 58, 57, 30, 29, 5, 0, 0, -3, -40)] == [False, True, False, True, False, True, True, False, True, False]
    assert g.listar()[0].concepto == "Seguro del coche"
    g.guardar(i, fecha=vence, concepto="Seguro", antelacion=[90], repetir_meses=12)
    assert toca(80) and not toca(30)
    siguiente, = g.resolver([i])
    assert siguiente > date.today() and (siguiente.month, siguiente.day) == (9, 30)
    assert g.resolver([i]) == []  # resolver dos veces no crea dos
    assert [a.estado for a in g.listar()] == ["CONFIRMADA"]


@pytest.mark.parametrize("malo", ["", "mañana", "-3", "30, x", "99999"])
def test_antelacion_no_valida(malo):
    with pytest.raises(ErrorGestor):
        leer_antelacion(malo)
    assert leer_antelacion("7; 30 7,0") == [30, 7, 0]


def test_datos_no_validos_y_documento_retirado(ent):
    g = ent.srv.alertas
    for mal in ({"fecha": date(1900, 1, 1), "concepto": "x"}, {"fecha": en(1), "concepto": "  "}):
        with pytest.raises(ErrorGestor):
            g.guardar(None, **mal)
    d = poner(ent, "a.txt", "08_FINANZAS")
    g.guardar(None, fecha=en(3), concepto="ITV", documento_id=d)
    ent.srv.organizador.a_papelera([d])
    assert not g.listar() and not g.por_avisar()  # no se avisa de lo que está en la papelera
    ent.srv.organizador.restaurar([d])
    assert len(g.listar()) == 1


def test_detectar_se_puede_cancelar(ent):
    dos_fotos(ent)
    with pytest.raises(Cancelado):
        ent.srv.alertas.detectar(cancelado=lambda: True)
    assert ent.srv.alertas.detectar() == 1


# --- IA simulada ----------------------------------------------------------------------
def test_ia_solo_propone_lo_que_esta_en_el_texto(ent, ia):  # noqa: F811
    fecha = f"{en(50):%d/%m/%Y}"
    poner(ent, "contrato.txt", "10_CONTRATOS_Y_SEGUROS", f"El presente acuerdo surtirá efectos, extinguiéndose llegado el {fecha}.")
    poner(ent, "secreto.txt", "10_CONTRATOS_Y_SEGUROS", "Clave PALABRAVETADA")
    ent.srv.config.ia_exclusiones = "PALABRAVETADA"
    ent.srv.buscador.leer_pendientes()
    g = ent.srv.alertas
    g.detectar()
    previos = len(g.listar())
    enviados, fuera, coste = g.previsto_ia()
    assert enviados == ["contrato.txt"] and fuera == 1 and coste > 0
    ia.respuesta = lambda m: {"vencimientos": [
        {"fecha": en(50).isoformat(), "concepto": "Fin de contrato", "cita": f"extinguiéndose llegado el {fecha}", "calculada": False, "explicacion": ""},
        {"fecha": en(90).isoformat(), "concepto": "Inventada", "cita": "vence el año que viene", "calculada": False, "explicacion": ""}]}
    nuevas, problemas = g.buscar_ia()
    assert not problemas and not any("PALABRAVETADA" in str(m) for m in ia.mensajes)
    assert nuevas == 1 - previos and [(a.fecha, a.segura, a.estado) for a in g.listar()] == [(en(50), False, "PENDIENTE")]
    assert g.previsto_ia()[0] == []  # no se paga dos veces


# --- avisos de Windows ----------------------------------------------------------------
def test_consulta_al_iniciar_windows(ent):
    ent.srv.alertas.guardar(None, fecha=en(5), concepto="ITV", persona="Ana Ruiz")
    assert avisos_windows.consultar(ent.datos) == []  # con el programa abierto ya avisa él
    ent.cerrar()
    aviso, = avisos_windows.consultar(ent.datos)
    assert avisos_windows.redactar([aviso]) == ("Tienes un vencimiento", "ITV (Ana Ruiz): dentro de 5 días")
    assert avisos_windows.consultar(ent.datos) == []  # no se repite
    assert avisos_windows.redactar([aviso] * 5)[1].endswith("y 2 más")
    ent.abrir()  # el bloqueo quedó libre


def test_consulta_no_actualiza_la_base(ent):
    ent.cerrar()
    with sqlite3.connect(ent.datos / "gestor.db") as c:
        c.execute("DROP TABLE vencimientos_revisados")
        c.execute("DROP TABLE alertas")
        c.execute("UPDATE alembic_version SET version_num='0004'")
    c.close()
    with pytest.raises(ErrorGestor):
        avisos_windows.consultar(ent.datos)
    ent.abrir()  # el programa sí, con copia previa
    assert any("antes-de-actualizar" in str(x) for x in ent.srv.copias.listar())
    assert ent.srv.alertas.guardar(None, fecha=en(5), concepto="ITV")


@pytest.fixture
def registro(monkeypatch):
    """Registro de Windows de mentira: las pruebas no tocan el del equipo."""
    import winreg
    datos = {}

    class Clave:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    def leer(k, n):
        if n not in datos:
            raise FileNotFoundError
        return datos[n], 1

    def borrar(k, n):
        if datos.pop(n, None) is None:
            raise FileNotFoundError
    monkeypatch.setattr(winreg, "OpenKey", lambda *a, **k: Clave())
    monkeypatch.setattr(winreg, "CreateKey", lambda *a, **k: Clave())
    monkeypatch.setattr(winreg, "QueryValueEx", leer)
    monkeypatch.setattr(winreg, "SetValueEx", lambda k, n, r, t, valor: datos.update({n: valor}))
    monkeypatch.setattr(winreg, "DeleteValue", borrar)
    return datos


def test_arranque_con_windows(registro):
    assert not avisos_windows.al_iniciar_windows()
    avisos_windows.fijar_al_iniciar(True)
    assert avisos_windows.al_iniciar_windows() and registro["GestorDocumentalAvisos"].endswith('main.py" --avisos')
    avisos_windows.fijar_al_iniciar(False)
    avisos_windows.fijar_al_iniciar(False)
    assert not registro


def test_notificacion_solo_si_se_puede_ensenar(ent, v, monkeypatch):  # noqa: F811
    ent.srv.alertas.guardar(None, fecha=en(5), concepto="ITV")
    enviados = []
    monkeypatch.setattr(QSystemTrayIcon, "showMessage", lambda self, *a: enviados.append(a[:2]))
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: False))
    v.avisador.mirar()
    assert not enviados and ent.srv.alertas.por_avisar()  # sin enseñarlo no se da por avisado
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True))
    ent.srv.config.notificaciones = False
    v.avisador.mirar()
    assert not enviados
    ent.srv.config.notificaciones = True
    v.avisador.mirar()
    v.avisador.mirar()
    assert enviados == [("Tienes un vencimiento", "ITV: dentro de 5 días")]
    v.avisador._pulsado()
    v.esperar()
    assert type(v.pila.currentWidget()).__name__ == "PaginaAlertas"


# --- pantallas ------------------------------------------------------------------------
def test_pagina_alertas(ent, v, monkeypatch):  # noqa: F811
    poner(ent, "dni.txt", "01_PERSONAL", mrz_dni(f"{en(20):%y%m%d}"), "Ana Ruiz", tipo_documental="DNI")
    poner(ent, "pasaporte.txt", "01_PERSONAL", "borroso", "Ana Ruiz", tipo_documental="Pasaporte")
    poner(ent, "aviso.txt", "09_ADMINISTRACION", "Dispone de un plazo de dos meses para alegar.", tipo_documental="Notificación",
          fecha_documento=date.today().isoformat())
    p = v.ir("Alertas y vencimientos")
    assert p.tabla.rowCount() == 0 and p.banda.isHidden() is False
    p._buscar()
    v.esperar()
    assert p.tabla.rowCount() == 2 and "2 fechas nuevas" in ent.avisos[-1] and "pasaporte.txt" in p.falta.text()
    assert {p.tabla.item(i, 5).text() for i in range(2)} == {"Clara", "Necesita revisión"}
    p.tabla.selectAll()
    ent.avisos.clear()
    p._confirmar()
    assert len(ent.avisos) == 1 and "aviso.txt" in ent.avisos[0] and "dni.txt" not in ent.avisos[0]
    assert {p.tabla.item(i, 4).text() for i in range(2)} == {"Confirmada"}
    p.tabla.selectRow(0)
    v.esperar()
    p._resolver()
    assert p.tabla.rowCount() == 1
    p.ver.setCurrentIndex(3)
    assert p.tabla.rowCount() == 1
    p.ver.setCurrentIndex(0)

    def poner_fecha(self):
        assert "pasaporte" in self.concepto.currentText().lower() and self.persona.currentText() == "Ana Ruiz"
        self.fecha.setText("32/13/2030")
        self.accept()
        assert "DD/MM/AAAA" in ent.avisos[-1] and not self.result()
        self.fecha.setText("01/02/2035")
        self.repetir.setCurrentIndex(self.repetir.findData(120))
        self.accept()
        return self.result()
    monkeypatch.setattr(DialogoAlerta, "exec", poner_fecha)
    p._poner()
    v.esperar()
    assert p.banda.isHidden() and p.tabla.rowCount() == 2
    p.tabla.selectAll()
    p._editar()
    assert "una sola fila" in p.estado.text()


def test_ia_pide_permiso_con_los_nombres(ent, v, ia):  # noqa: F811
    poner(ent, "contrato.txt", "10_CONTRATOS_Y_SEGUROS", "Texto sin fechas")
    p = v.ir("Alertas y vencimientos")
    ia.respuesta = lambda m: {"vencimientos": []}
    p._buscar_ia()
    v.esperar()
    assert "contrato.txt" in ent.avisos[0] and "Coste máximo" in ent.avisos[0] and "No se han encontrado" in ent.avisos[1]
    p._buscar_ia()
    v.esperar()
    assert "No hay documentos nuevos" in ent.avisos[-1]


def test_inicio_explorador_y_buscador(ent, v, monkeypatch):  # noqa: F811
    d = poner(ent, "dni.txt", "01_PERSONAL", mrz_dni(f"{en(-5):%y%m%d}"), "Ana Ruiz", tipo_documental="DNI")
    poner(ent, "poliza.txt", "10_CONTRATOS_Y_SEGUROS", f"La póliza vence el {en(300):%d/%m/%Y}.", tipo_documental="Póliza de seguro")
    poner(ent, "luz.txt", "06_VIVIENDA", "Factura", "Ana Ruiz", tipo_documental="Factura", fecha_documento="2025-01-31")
    ent.srv.buscador.leer_pendientes()
    p = v.ir("Inicio")
    assert (p.valores["vencen"].text(), p.valores["por_confirmar"].text()) == ("0", "2")
    assert p.vencimientos.item(0, 1).text() == "Venció hace 5 días"
    ent.srv.alertas.confirmar([ent.srv.alertas.listar()[0].id])
    assert v.ir("Inicio").valores["vencen"].text() == "1"
    p.pestanas.setCurrentIndex(1)
    assert p.cuadro.rowCount() == 3
    for i in range(p.reparto.count()):
        p.reparto.setCurrentIndex(i)
    assert p.cuadro.horizontalHeaderItem(0).text() == "Mes"
    assert repartir(ent.srv.bd, "Persona")[0][:2] == ("Ana Ruiz", 2) and gasto_ia(ent.srv.bd) == []

    b = ent.srv.buscador
    assert nombres(b.buscar("documentos pendientes de renovar")) == ["dni.txt"] == nombres(b.buscar("dni caducados"))
    assert "Caducidad de DNI" in b.buscar("caducados").resultados[0].motivo and not nombres(b.buscar("facturas que vencen"))

    p = v.ir("Explorador documental")
    p.tabla.seleccionar({d})
    v.esperar()
    assert "Caducidad de DNI" in p.vinculos.text()
    vistos = []
    monkeypatch.setattr(DialogoAlerta, "exec", lambda self: vistos.append((self.aviso is not None, self.ficha.nombre)))
    p._vencimiento()
    p.tabla.clearSelection()
    p.tabla.seleccionar({x.id for x in ent.docs() if x.ruta.endswith("luz.txt")})
    p._vencimiento()
    v.esperar()
    assert vistos == [(True, "dni.txt"), (False, "luz.txt")]


def test_configurar_avisos(ent, v, registro):  # noqa: F811
    p = v.ir("Configuración")
    assert p.antelacion.text() == "60, 30, 7, 0" and not p.al_iniciar.isChecked()
    p.antelacion.setText("mal")
    p._guardar_avisos()
    assert "separados por comas" in ent.avisos[-1] and not registro
    p.antelacion.setText("15, 1")
    p.al_iniciar.setChecked(True)
    p._guardar_avisos()
    assert registro
    v.close()
    ent.srv.config = type(ent.srv.config).cargar(ent.srv.config.ruta)
    assert ent.srv.config.avisos_antelacion == [15, 1]
