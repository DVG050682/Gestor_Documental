import threading
import time

import pytest

from gestor_documental.ai.ai_provider import ErrorIA, Respuesta, Uso
from gestor_documental.errors import ErrorGestor
from gestor_documental.security.credentials_manager import guardar_clave

BASE = {"tipo_documental": "Factura", "asunto": "Luz de enero", "resumen": "Factura de luz.", "motivo": "Es de la vivienda",
        "fecha_documento": "2025-01-31", "fecha_dudosa": False, "organismo": "Eléctrica Ficticia",
        "personas": [{"nombre": "Ana Ruiz Gil", "rol": "titular"}], "carpeta": "06_VIVIENDA/Luz", "confianza": "alta"}


class IAFalsa:
    modelo = "falso"

    def __init__(self):
        self.mensajes, self.respuesta, self.espera = [], BASE, 0
        self.activas = self.maximo = 0
        self.candado = threading.Lock()

    def completar(self, instrucciones, mensaje, esquema):
        with self.candado:
            self.mensajes.append(mensaje)
            self.activas += 1
            self.maximo = max(self.maximo, self.activas)
        time.sleep(self.espera)
        with self.candado:
            self.activas -= 1
        r = self.respuesta(mensaje) if callable(self.respuesta) else self.respuesta
        if isinstance(r, Exception):
            raise r
        return Respuesta(dict(r), Uso(1000, 200))


@pytest.fixture
def ia(ent):
    falsa, c = IAFalsa(), ent.srv.config
    c.ia_activa = True
    ent.srv.ia.proveedor = lambda: ent.srv.ia.comprobar_activa() or falsa
    return falsa


def ver(ent):
    return ent.srv.bandeja.sincronizar().entradas


def analizar(ent, **kw):
    return ent.srv.bandeja.analizar([e.id for e in ver(ent)], **kw)


def test_ciclo_completo_copiando(ent, ia):
    f = ent.archivo("luz.txt", "Factura de luz")
    e = ver(ent)[0]
    assert e.estado == "NUEVO" and not ent.docs()
    assert not analizar(ent).errores
    e = ver(ent)[0]
    assert (e.estado, e.propuesta["carpeta"], e.propuesta["confianza"]) == ("ANALIZADO", "06_VIVIENDA/Luz", "alta")
    assert not ent.docs()  # analizar no mueve nada
    assert not ent.srv.bandeja.aprobar([e.id]).errores
    d = ent.docs()[0]
    assert f.exists() and d.ruta == "bib://06_VIVIENDA/Luz/luz.txt"
    assert (d.tipo_documental, str(d.fecha_documento), d.organismo) == ("Factura", "2025-01-31", "Eléctrica Ficticia")
    persona = ent.srv.personas.listar()[0]
    assert (persona["nombre"], persona["estado"], persona["documentos"]) == ("Ana Ruiz Gil", "PROPUESTA", 1)
    assert ver(ent)[0].estado == "INCORPORADO"
    assert ent.srv.bandeja.aprobar([e.id]).errores == ["luz.txt: ya hay un documento idéntico en la biblioteca."]
    ent.srv.recuperacion.deshacer(ent.srv.organizador.operaciones()[0].id)
    assert ver(ent)[0].estado == "ANALIZADO"  # al deshacer vuelve a estar pendiente


def test_aprobar_moviendo_y_modificando(ent, ia):
    f = ent.archivo("luz.txt")
    analizar(ent)
    i = ver(ent)[0].id
    ent.srv.bandeja.modificar([i], {"carpeta": "08_finanzas/Recibos", "fecha_documento": None})
    ent.srv.bandeja.aprobar([i], copiar=False)
    assert not f.exists() and ent.docs()[0].ruta == "bib://08_FINANZAS/Recibos/luz.txt"
    assert ent.docs()[0].fecha_documento is None and not ver(ent)
    ent.archivo("luz2.txt", "otra")
    analizar(ent)
    assert "Factura de Eléctrica Ficticia → 08_FINANZAS/Recibos" in ia.mensajes[-1]  # aprende de la corrección


def test_cache_no_repite_consultas(ent, ia):
    ent.archivo("a.txt", "mismo")
    analizar(ent)
    analizar(ent)
    ent.archivo("b.txt", "mismo")  # mismo contenido con otro nombre
    assert all(e.estado == "ANALIZADO" for e in ver(ent))
    analizar(ent)
    assert len(ia.mensajes) == 1
    analizar(ent, repetir=True)
    assert len(ia.mensajes) == 3


def test_exclusiones_y_desactivacion_no_envian_nada(ent, ia):
    ent.srv.config.ia_exclusiones = "Médico\nprivado"
    ent.archivo("a.txt", "Informe MEDICO reservado")
    (ent.origen / "Privado").mkdir()
    ent.archivo("Privado/b.txt", "nada especial")
    ent.archivo("c.txt", "normal")
    analizar(ent)
    assert len(ia.mensajes) == 1 and "normal" in ia.mensajes[0]
    assert sorted(e.estado for e in ver(ent)) == ["ANALIZADO", "EXCLUIDO", "EXCLUIDO"]
    excluida = next(e for e in ver(ent) if e.estado == "EXCLUIDO")
    assert "NO se enviará" in ent.srv.bandeja.previsualizar_envio(excluida.id)
    ent.srv.config.ia_activa = False
    with pytest.raises(ErrorIA, match="desactivado"):
        analizar(ent, repetir=True)
    assert len(ia.mensajes) == 1


def test_el_mensaje_no_lleva_rutas_ni_personas(ent, ia):
    ent.srv.personas.crear("Persona Secreta")
    ent.archivo("a.txt", "x" * 50_000 + "FINAL")
    analizar(ent)
    m = ia.mensajes[0]
    assert str(ent.origen) not in m and "Persona Secreta" not in m
    assert len(m) < 25_000 and m.count("FINAL") == 1 and "omitido" in m
    assert "principio y el final" in ver(ent)[0].aviso
    assert m in ent.srv.bandeja.previsualizar_envio(ver(ent)[0].id)


def test_presupuesto_y_maximo_diario(ent, ia):
    for i in range(6):
        ent.archivo(f"{i}.txt", str(i))
    ent.srv.config.ia_max_diario = 2
    r = analizar(ent)
    assert len(ia.mensajes) == 2 and len(r.correctas) == 2 and "máximo de consultas" in r.errores[0]
    assert sum(e.estado == "NUEVO" for e in ver(ent)) == 4  # siguen pendientes, no en error
    assert ent.srv.ia.consumo() == {"mes": pytest.approx(2 * (1000 * 4 + 200 * 20) / 1e6), "hoy": 2}
    ent.srv.config.ia_max_diario, ent.srv.config.ia_presupuesto_mensual = 100, 0.02
    assert "presupuesto" in analizar(ent).errores[0] and len(ia.mensajes) == 2


def test_limite_simultaneo_y_pausa(ent, ia):
    for i in range(8):
        ent.archivo(f"{i}.txt", str(i))
    ia.espera, ent.srv.config.ia_simultaneas = 0.05, 3
    analizar(ent, cancelado=lambda: len(ia.mensajes) >= 4)
    hechas = len(ia.mensajes)
    assert 4 <= hechas <= 7 and 2 <= ia.maximo <= 3
    analizar(ent)  # reanudar solo consulta lo que faltaba
    assert len(ia.mensajes) == 8 and all(e.estado == "ANALIZADO" for e in ver(ent))


def test_errores_por_documento_y_generales(ent, ia):
    ent.archivo("a.txt", "bueno")
    ent.archivo("b.txt", "malo")
    ent.archivo("c.zip", "x")
    ia.respuesta = lambda m: ErrorIA("declinado", uso=Uso(10, 0)) if "malo" in m else BASE
    r = analizar(ent)
    assert len(r.correctas) == 1 and len(r.errores) == 2
    assert {e.ruta[-5]: e.estado for e in ver(ent)} == {"a": "ANALIZADO", "b": "ERROR", "c": "ERROR"}
    ent.archivo("d.txt", "nuevo")
    ia.respuesta = ErrorIA("sin conexión", detener=True)
    nueva = next(e for e in ver(ent) if e.estado == "NUEVO")
    assert "detenido" in ent.srv.bandeja.analizar([nueva.id]).errores[0]
    assert sum(e.estado == "NUEVO" for e in ver(ent)) == 1


@pytest.mark.parametrize("carpeta", ["../../Windows", "C:/Windows", ".gestor_documental/x", "INVENTADA/x", "",
                                     "03_SALUD/a/b/c/d", "03_SALUD/<script>"])
def test_carpeta_peligrosa_de_la_ia_va_a_revision(ent, ia, carpeta):
    ia.respuesta = {**BASE, "carpeta": carpeta}
    ent.archivo("a.txt")
    analizar(ent)
    p = ver(ent)[0].propuesta
    assert (p["carpeta"], p["confianza"]) == ("99_PENDIENTE_REVISION", "baja")


def test_datos_dudosos_de_la_ia(ent, ia):
    ia.respuesta = {**BASE, "fecha_documento": "2999-01-01", "confianza": "total",
                    "personas": [{"nombre": " "}, 7, {"nombre": "Ana  Ruiz", "rol": "jefa"}]}
    ent.archivo("a.txt")
    analizar(ent)
    p = ver(ent)[0].propuesta
    assert p["fecha_documento"] is None and p["fecha_dudosa"] and p["confianza"] == "baja"
    assert p["personas"] == [{"nombre": "Ana Ruiz", "rol": "relacionada"}] and not ent.srv.bandeja.confianza_alta()
    ia.respuesta = {"cualquier": "cosa"}
    assert "formato" in analizar(ent, repetir=True).errores[0]


def test_reutiliza_carpetas_equivalentes(ent, ia):
    (ent.destino / "03_SALUD" / "Análisis Clínicos").mkdir()
    ia.respuesta = {**BASE, "carpeta": "03_salud/analisis_clinicos"}
    ent.archivo("a.txt")
    analizar(ent)
    assert ver(ent)[0].propuesta["carpeta"] == "03_SALUD/Análisis Clínicos"


def test_sin_ia_se_clasifica_a_mano(ent):
    ent.archivo("a.zip", "x")
    i = ver(ent)[0].id
    assert "falta elegir la carpeta" in ent.srv.bandeja.aprobar([i]).errores[0]
    ent.srv.bandeja.modificar([i], {"carpeta": "05_TRABAJO"})
    assert not ent.srv.bandeja.aprobar([i]).errores and len(ent.docs()) == 1
    with pytest.raises(ErrorGestor, match="fecha"):
        ent.srv.bandeja.modificar([i], {"fecha_documento": "31/02/2025"})


def test_archivo_cambiado_tras_revisarlo_no_se_aprueba(ent, ia):
    f = ent.archivo("a.txt", "uno")
    analizar(ent)
    i = ver(ent)[0].id
    f.write_text("dos, distinto")
    assert "ha cambiado" in ent.srv.bandeja.aprobar([i]).errores[0] and not ent.docs()
    e = ver(ent)[0]
    assert e.estado == "NUEVO" and e.propuesta is None


def test_decisiones_se_conservan_y_desaparecidos_se_quitan(ent, ia):
    a = ent.archivo("a.txt", "a")
    ent.archivo("b.txt", "b")
    ids = {e.ruta[-5]: e.id for e in ver(ent)}
    ent.srv.bandeja.marcar([ids["a"]], "RECHAZADO")
    ent.srv.bandeja.marcar([ids["b"]], "POSPUESTO")
    ent.reabrir()
    assert {e.ruta[-5]: e.estado for e in ver(ent)} == {"a": "RECHAZADO", "b": "POSPUESTO"}
    a.unlink()
    assert len(ver(ent)) == 1


def test_cierre_entre_la_copia_y_los_metadatos(ent, ia):
    ent.archivo("a.txt")
    analizar(ent)
    ent.srv.bandeja._guardar_metadatos = lambda *a: (_ for _ in ()).throw(RuntimeError("corte"))
    with pytest.raises(RuntimeError):
        ent.srv.bandeja.aprobar([ver(ent)[0].id])
    assert ent.docs()[0].tipo_documental is None
    ent.reabrir()
    assert ver(ent)[0].estado == "INCORPORADO"
    assert ent.docs()[0].tipo_documental == "Factura" and ent.srv.personas.listar()


def test_archivo_que_se_esta_copiando(ent):
    import msvcrt
    f = ent.archivo("grande.txt", "x" * 100)
    with open(f, "rb+") as abierto:
        msvcrt.locking(abierto.fileno(), msvcrt.LK_NBLCK, 100)
        b = ent.srv.bandeja.sincronizar()
        abierto.seek(0)
        msvcrt.locking(abierto.fileno(), msvcrt.LK_UNLCK, 100)
    assert b.inestables == 1 and not b.entradas
    assert len(ver(ent)) == 1


def test_detectar_mientras_se_analiza(ent, ia):
    for i in range(12):
        ent.archivo(f"{i}.txt", str(i))
    ids, ia.espera, fallos = [e.id for e in ver(ent)], 0.02, []

    def sincronizar():
        try:
            for _ in range(15):
                ver(ent)
        except Exception as e:
            fallos.append(e)
    hilo = threading.Thread(target=sincronizar)
    hilo.start()
    r = ent.srv.bandeja.analizar(ids)
    hilo.join()
    assert not fallos and not r.errores and all(e.estado == "ANALIZADO" for e in ver(ent))


def test_la_clave_no_se_guarda_en_disco(ent):
    guardar_clave("anthropic", " sk-secreta-123 ")
    ent.srv.config.ia_activa = True
    ent.srv.config.guardar()
    copia = ent.srv.copias.crear()
    assert ent.srv.ia.proveedor().cliente.api_key == "sk-secreta-123"
    ent.cerrar()
    archivos = [f for f in ent.datos.rglob("*") if f.is_file() and f.name != "gestor.lock"]
    assert copia in archivos and all(b"sk-secreta" not in f.read_bytes() for f in archivos)
