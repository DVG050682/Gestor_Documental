"""Inglés y chino: catálogos completos, pantallas sin restos de español y datos guardados siempre en español."""
import ast
import re
from datetime import date, timedelta
from pathlib import Path

import pytest
from PySide6.QtWidgets import (QAbstractButton, QApplication, QComboBox, QLabel, QLineEdit, QListWidget, QTableWidget, QTabWidget,
                               QTreeWidget)

from gestor_documental import i18n
from gestor_documental.config import Configuracion
from gestor_documental.i18n import IDIOMAS, mensaje, poner_idioma, tr
from gestor_documental.interface import alerts_window, common, inbox_window, main_window, relations_window, settings_window
from gestor_documental.interface.main_window import VentanaPrincipal
from gestor_documental.textos_interfaz import TEXTOS
from gestor_documental.textos_mensajes import MENSAJES

RAIZ = Path(i18n.__file__).parent
OTROS = ("en", "zh")
HUECO = re.compile(r"\{\d[*#;@]?\}")


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def clave(nodo) -> str | None:
    if isinstance(nodo, ast.Constant):
        return nodo.value if isinstance(nodo.value, str) else None
    if isinstance(nodo, (ast.TemplateStr, ast.JoinedStr)):
        texto, n = "", 0
        for v in nodo.values:
            if isinstance(v, ast.Constant):
                texto += v.value
            else:
                texto, n = texto + f"{{{n}}}", n + 1
        return texto
    return None


def llamadas(carpeta: str = "**"):
    for archivo in [*RAIZ.glob(f"{carpeta}/*.py"), RAIZ.parent / "main.py"]:
        for n in ast.walk(ast.parse(archivo.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call):
                yield archivo, n


# --- catálogos ------------------------------------------------------------------------
def test_todo_lo_marcado_tiene_traduccion():
    faltan = {c for _, n in llamadas() if isinstance(n.func, ast.Name) and n.func.id == "tr" and n.args
              and (c := clave(n.args[0])) and c not in TEXTOS}
    assert not faltan


def test_las_traducciones_conservan_los_datos():
    for catalogo in (TEXTOS, MENSAJES):
        for es, traducciones in catalogo.items():
            for t in traducciones:
                assert t.strip() and sorted(HUECO.findall(es)) == sorted(HUECO.findall(t)), es


def test_los_errores_y_avances_del_programa_se_traducen():
    """Todo lo que se lanza como error o se enseña como avance fuera de la interfaz."""
    def textos(nodo):
        for n in ast.walk(nodo):
            if isinstance(n, (ast.Constant, ast.JoinedStr)) and (c := clave(n)) and re.search(r"[a-zñ]{3,}.* ", c):
                yield c
    vistos = 0
    for archivo in RAIZ.glob("**/*.py"):
        if "interface" in archivo.parts or "migrations" in archivo.parts:
            continue
        for n in ast.walk(ast.parse(archivo.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Raise) and isinstance(n.exc, ast.Call) and ast.unparse(n.exc.func) != "ValueError" and archivo.name != "classifier.py":  # ese no sale de ahí
                partes = n.exc.args
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "progreso":
                partes = n.args[1:]
            else:
                continue
            for parte in partes:
                c = next(textos(parte), None)
                if c is None or parte is not None and not isinstance(parte, (ast.Constant, ast.JoinedStr)):
                    continue
                ejemplo = HUECO.sub("7", c)
                for idioma in OTROS:
                    poner_idioma(idioma)
                    assert mensaje(ejemplo) != ejemplo, (archivo.name, c)
                vistos += 1
    assert vistos > 80


# --- traducir -------------------------------------------------------------------------
def test_en_espanol_no_cambia_nada():
    n = 3
    assert tr("Guardar") == "Guardar" and tr(t"{n} archivos") == "3 archivos" and mensaje("Correcto") == "Correcto"
    assert poner_idioma("klingon") == "es"


def test_los_datos_no_se_reinterpretan():
    poner_idioma("en")
    nombre, coste = "raro {0} {1}.pdf", 1.23456
    assert tr(t"Abrir {nombre}") == "Open raro {0} {1}.pdf"
    assert tr(t"{coste:.2f} $ en total.") == "1.23 $ in total."
    # Un archivo que se llama como un mensaje sigue llamándose igual.
    assert mensaje("Copiando documentos: 3 de 5 · Caducidad de DNI.pdf") == "Copying documents: 3 of 5 · Caducidad de DNI.pdf"
    assert mensaje("Una frase cualquiera de la IA. Otra más.") == "Una frase cualquiera de la IA. Otra más."


@pytest.mark.parametrize("texto, en, zh", [
    ("venció hace 5 días", "expired 5 days ago", "5 天前已到期"),
    ("Dentro de 9 días", "In 9 days", "9 天后"),
    ("Caducidad de pasaporte (Ana): hoy\ny 2 más", "Passport expiry (Ana): today\nand 2 more", "护照到期（Ana）：今天\n另有 2 项"),
    ("a.pdf: El PDF está protegido con contraseña.", "a.pdf: The PDF is password-protected.", "a.pdf: PDF 受密码保护。"),
    ("Aprobado por el usuario. IA (alta): Es una factura.", "Approved by the user. AI (high): Es una factura.",
     "由用户批准。AI（高）：Es una factura."),
    ("⚠ Hay una versión más reciente: b.pdf · Documentos relacionados: 2 (1 por revisar)",
     "⚠ There is a more recent version: b.pdf · Linked documents: 2 (1 to review)", "⚠ 有更新的版本：b.pdf · 关联文档：2（1 个待检查）")])
def test_mensajes_compuestos(texto, en, zh):
    poner_idioma("en")
    assert mensaje(texto) == en
    poner_idioma("zh")
    assert mensaje(texto) == zh


# --- pantallas ------------------------------------------------------------------------
def visibles(ventana):
    for w in [ventana, *ventana.findChildren(object)]:
        if isinstance(w, (QLabel, QAbstractButton)):
            yield w.text()
        if isinstance(w, QLineEdit):
            yield w.placeholderText()
        if isinstance(w, QComboBox) and w.objectName() != "idiomas":
            yield from (w.itemText(i) for i in range(w.count()))
        if isinstance(w, QTabWidget):
            yield from (w.tabText(i) for i in range(w.count()))
        if isinstance(w, QListWidget):
            yield from (w.item(i).text() for i in range(w.count()))
        if isinstance(w, QTableWidget):
            yield from (w.horizontalHeaderItem(i).text() for i in range(w.columnCount()))
            yield from (c.text() for i in range(w.rowCount()) for j in range(w.columnCount()) if (c := w.item(i, j)))
        if isinstance(w, QTreeWidget):
            yield from (w.headerItem().text(i) for i in range(w.columnCount()))
        if hasattr(w, "toolTip"):
            yield w.toolTip()


@pytest.mark.parametrize("idioma", OTROS)
def test_ninguna_pantalla_queda_en_espanol(app, ent, idioma):
    srv = ent.srv
    ent.incorporar("seguro.txt", "07_VEHICULOS", f"La póliza vence el {date.today() + timedelta(40):%d/%m/%Y}")
    ent.incorporar("viejo.txt", "07_VEHICULOS", "otra cosa")
    srv.organizador.a_papelera([ent.docs()[0].id])
    ent.archivo("pendiente.txt")
    srv.buscador.leer_pendientes()
    srv.alertas.guardar(None, fecha=date.today() + timedelta(3), concepto="Renovación de seguro", persona="", documento_id=None,
                        antelacion=None, repetir_meses=0, notas="")
    poner_idioma(idioma)
    ventana = VentanaPrincipal(srv)
    ventana.show()
    try:
        # Lo que se escribe igual en los dos idiomas no cuenta.
        columna = OTROS.index(idioma)
        espanol = {es for catalogo in (TEXTOS, MENSAJES) for es, t in catalogo.items() if t[columna] != es and not HUECO.search(es)}
        espanol -= {t[columna] for catalogo in (TEXTOS, MENSAJES) for t in catalogo.values()}
        vistos = set()
        for i in range(ventana.menu.count()):
            ventana.menu.setCurrentRow(i)
            for _ in range(15):
                main_window.ejecutar.__globals__["QThreadPool"].globalInstance().waitForDone()
                app.processEvents()
            vistos |= set(visibles(ventana))
        assert len(vistos) > 250
        assert not vistos & espanol
        raros = {v for v in vistos if re.search(r"[¿¡«»ñ]|[áéíóú]", v)} - {IDIOMAS["es"]}
        assert not raros
    finally:
        ventana.close()


# --- lo guardado sigue en español -----------------------------------------------------
@pytest.mark.parametrize("idioma", OTROS)
def test_el_concepto_y_los_papeles_se_guardan_en_espanol(app, ent, idioma):
    srv = ent.srv
    poner_idioma(idioma)
    dialogo = alerts_window.DialogoAlerta(None, srv, concepto="Caducidad de DNI")
    assert dialogo.concepto.currentText() == tr("Caducidad de DNI") != "Caducidad de DNI"
    dialogo.fecha.setText("01/02/2030")
    dialogo.accept()
    aviso = srv.alertas.listar()[0]
    assert aviso.concepto == "Caducidad de DNI"
    otro = alerts_window.DialogoAlerta(None, srv, aviso)
    otro.concepto.setCurrentText(tr("Fin de garantía"))
    otro.accept()
    assert srv.alertas.listar()[0].concepto == "Fin de garantía"
    propio = alerts_window.DialogoAlerta(None, srv, aviso)
    propio.concepto.setCurrentText("Lo mío")
    propio.accept()
    assert srv.alertas.listar()[0].concepto == "Lo mío"

    personas = [{"nombre": "Ana Ruiz", "rol": "titular"}, {"nombre": "Luis Gil", "rol": "relacionada"}]
    assert "titular" not in inbox_window.personas_a_texto(personas)
    assert inbox_window.texto_a_personas(inbox_window.personas_a_texto(personas)) == personas


def test_escritura_china_en_la_ficha():
    assert inbox_window.texto_a_personas("Ana Ruiz；王芳（相关）") == [{"nombre": "Ana Ruiz", "rol": "titular"},
                                                                 {"nombre": "王芳", "rol": "relacionada"}]


@pytest.mark.parametrize("idioma, palabra, borra", [("es", "ELIMINAR", True), ("en", "DELETE", True), ("zh", "DELETE", True),
                                                    ("en", "ELIMINAR", True), ("es", "DELETE", False), ("en", "delete", False)])
def test_eliminar_exige_la_palabra_de_cada_idioma(app, ent, monkeypatch, idioma, palabra, borra):
    srv = ent.srv
    ent.incorporar()
    doc = ent.docs()[0].id
    srv.organizador.a_papelera([doc])
    poner_idioma(idioma)
    ventana = VentanaPrincipal(srv)
    from gestor_documental.interface import recovery_window
    monkeypatch.setattr(recovery_window.QInputDialog, "getText", lambda *a, **k: (palabra, True))
    errores = []
    monkeypatch.setattr(recovery_window, "avisar_error", lambda _, e: errores.append(e))
    pagina = next(ventana.pila.widget(i) for i in range(ventana.pila.count())
                  if isinstance(ventana.pila.widget(i), recovery_window.PaginaRecuperacion))
    pagina.refrescar()
    pagina.papelera.selectRow(0)
    pagina._eliminar()
    for _ in range(15):
        common.QThreadPool.globalInstance().waitForDone()
        app.processEvents()
    assert bool(ent.docs("PAPELERA")) != borra and bool(errores) != borra
    ventana.close()


# --- elegir idioma --------------------------------------------------------------------
def test_cambiar_de_idioma_se_guarda_y_reabre_la_ventana(app, ent):
    srv = ent.srv
    ventana = VentanaPrincipal(srv)
    ventana.show()
    pagina = next(ventana.pila.widget(i) for i in range(ventana.pila.count())
                  if isinstance(ventana.pila.widget(i), settings_window.PaginaConfiguracion))
    assert [pagina.idioma.itemText(i) for i in range(pagina.idioma.count())] == ["Español", "English", "简体中文"]
    pagina.idioma.setCurrentIndex(2)
    pagina._cambiar_idioma()
    assert ventana.otro_idioma and not ventana.isVisible()
    assert Configuracion.cargar(ent.datos / "config.json").idioma == "zh"


def test_main_vuelve_a_abrir_en_el_idioma_nuevo(app, ent, monkeypatch):
    import main
    srv = ent.srv
    titulos, vueltas = [], []

    class Aplicacion:
        def __getattr__(self, nombre):
            return getattr(app, nombre)

        def exec(self):
            ventana = next(w for w in app.topLevelWidgets() if isinstance(w, VentanaPrincipal) and w.isVisible())
            titulos.append((ventana.windowTitle(), ventana.menu.currentItem().text()))
            vueltas.append(1)
            if len(vueltas) < 3:
                srv.config.idioma = ("en", "zh")[len(vueltas) - 1]
                ventana.cambiar_idioma()
            else:
                ventana.close()
            return 0
    falsa = Aplicacion()
    assert main.mostrar(falsa, srv, main.IdiomaQt(app)) == 0
    assert titulos == [("Gestor documental inteligente", "Inicio"), ("Smart document manager", "Settings"), ("智能文档管理器", "设置")]


def test_primera_vez_se_puede_elegir_antes_que_nada(app, tmp_path):
    from gestor_documental.services import Servicios
    srv = Servicios(tmp_path / "datos")
    srv.iniciar()
    try:
        dialogo = settings_window.DialogoInicial(srv)
        dialogo.idioma.setCurrentIndex(1)
        dialogo._cambiar_idioma()
        assert dialogo.result() == dialogo.OTRO_IDIOMA
        nuevo = settings_window.DialogoInicial(srv)
        assert nuevo.windowTitle() == "Initial setup"
        (tmp_path / "a").mkdir()
        srv.configurar(tmp_path / "a", tmp_path / "b")
        assert Configuracion.cargar(tmp_path / "datos" / "config.json").idioma == "en"
        assert (tmp_path / "b" / "01_PERSONAL").is_dir()  # las carpetas no dependen del idioma
    finally:
        srv.cerrar()


def test_una_configuracion_anterior_sigue_en_espanol(tmp_path):
    (tmp_path / "config.json").write_text('{"carpeta_origen": "C:/x"}', encoding="utf-8")
    assert Configuracion.cargar(tmp_path / "config.json").idioma == "es"


def test_la_ia_responde_en_el_idioma_elegido(ent):
    asistente = ent.srv.asistente
    antes = asistente._entender(), asistente._responder()
    assert "en español, de una" in antes[1]
    asistente.config.idioma = "zh"
    assert "en chino simplificado, de una" in asistente._responder() and asistente._entender() != antes[0]


def test_enlazar_usa_la_opcion_y_no_su_texto(app, ent):
    srv = ent.srv
    ent.incorporar("a.txt", texto="uno")
    ent.incorporar("b.txt", texto="dos")
    a, b = sorted(ent.docs(), key=lambda d: d.ruta)
    from gestor_documental.documents.catalog import fichas
    poner_idioma("en")
    dialogo = relations_window.DialogoElegir(None, srv, fichas(srv.bd)[a.id])
    dialogo.tabla.selectRow(0)
    dialogo.que_es.setCurrentIndex(2)  # «It is an earlier version»
    dialogo.accept()
    v = srv.relaciones.listar()[0]
    assert (v.a.id, v.b.id, v.tipo) == (b.id, a.id, "VERSION")


def test_estados_de_consultas_y_motivos_de_copias_traducidos():
    """Se componen al mostrarlos (`tr(variable)`), así que no los ve la búsqueda de textos en el código."""
    raiz = Path(__file__).parent.parent / "gestor_documental"
    codigo = "\n".join(a.read_text("utf8") for a in raiz.rglob("*.py"))
    motivos = set(re.findall(r'(?:copias|self)\.crear\("([\w-]+)"\)', codigo)) | {"manual"}
    estados = set(re.findall(r'_anotar\(fila\.id, "(\w+)"', codigo)) | {"EN_CURSO"}
    assert len(motivos) >= 6 and "CORRECTA" in estados
    for clave in motivos | estados:
        assert re.sub("[-_]", " ", clave).capitalize() in TEXTOS, clave


def test_los_tres_manuales_dicen_lo_mismo():
    """Mismos apartados, tablas, listas e imágenes; todos los enlaces e imágenes existen."""
    docs = RAIZ.parent / "docs"
    manuales = {c: (docs / ("MANUAL.html" if c == "es" else f"MANUAL.{c}.html")).read_text("utf8") for c in IDIOMAS}

    def esquema(texto: str) -> list[str]:
        cuerpo = re.sub(r"imagenes/(?:en|zh)/", "imagenes/", texto[texto.index('<h2 id="empezar">'):])
        # La fila del buscador «solo entiende español» no hace falta en el manual en español.
        cuerpo = re.sub(r'<div class="aviso"><b>(?:The free search only|免费搜索只懂).*?</div>', "", cuerpo)
        return re.findall(r'<h[23][^>]*>|<(?:tr|td|th|li|ol|ul|pre)>|src="[^"]+"', cuerpo)
    for codigo, texto in manuales.items():
        assert esquema(texto) == esquema(manuales["es"]), codigo
        for destino in re.findall(r'(?:href|src)="([^"#][^"]*)"', texto):
            assert (docs / destino).is_file(), destino
        assert set(re.findall(r'href="#([^"]+)"', texto)) <= set(re.findall(r'id="([^"]+)"', texto))


def test_el_boton_abre_el_manual_del_idioma():
    for codigo, nombre in (("es", "MANUAL.html"), ("en", "MANUAL.en.html"), ("zh", "MANUAL.zh.html")):
        poner_idioma(codigo)
        assert main_window.ruta_manual().name == nombre and main_window.ruta_manual().is_file()
