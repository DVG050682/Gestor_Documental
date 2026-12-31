import shutil

import docx
import openpyxl
import pymupdf
import pytest

from gestor_documental.documents.document_reader import leer, miniatura
from gestor_documental.documents import pdf_reader
from gestor_documental.documents.pdf_reader import OCR
from gestor_documental.errors import ErrorGestor


def pdf(ruta, texto="Factura de electricidad número 4471", imagen=False, **guardar):
    d = pymupdf.open()
    d.new_page().insert_text((60, 100), texto, fontsize=20)
    if imagen:  # simula un escaneo: la página es una foto, sin texto
        mapa, d = d[0].get_pixmap(dpi=150), pymupdf.open()
        pagina = d.new_page()
        pagina.insert_image(pagina.rect, pixmap=mapa)
    d.save(ruta, **guardar)
    return ruta


def test_pdf_con_texto_y_escaneado(tmp_path):
    r = leer(pdf(tmp_path / "a.pdf"))
    assert "Factura de electricidad" in r.texto and r.metodo == "TEXTO"
    r = leer(pdf(tmp_path / "b.pdf", imagen=True))
    assert "electricidad número 4471" in r.texto and r.metodo == OCR
    assert miniatura(tmp_path / "b.pdf").startswith(b"\x89PNG")


def test_foto(tmp_path):
    pymupdf.open(pdf(tmp_path / "a.pdf"))[0].get_pixmap(dpi=150).save(tmp_path / "foto.png")
    r = leer(tmp_path / "foto.png")
    assert "electricidad" in r.texto and r.metodo == OCR


TEXTO_DNI = ["DOCUMENTO NACIONAL DE IDENTIDAD", "APELLIDOS SOTO LIN", "NOMBRE HUGO", "FECHA DE NACIMIENTO 20 06 2021",
             "NACIONALIDAD ESP", "DOMICILIO CALLE INVENTADA 7", "HIJO DE PABLO Y MEI"]


@pytest.fixture(scope="module")
def girada(tmp_path_factory):
    """Foto de un documento ficticio en la posición que se pida."""
    carpeta = tmp_path_factory.mktemp("giros")

    def crear(giro, escala=2.0):
        doc = pymupdf.open()
        pagina = doc.new_page(width=420, height=300)
        for i, linea in enumerate(TEXTO_DNI):
            pagina.insert_text((30, 45 + i * 34), linea, fontsize=15)
        ruta = carpeta / f"{giro}-{escala}.png"
        pagina.get_pixmap(matrix=pymupdf.Matrix(escala, escala).prerotate(giro), alpha=False).save(ruta)
        return ruta
    return crear


@pytest.mark.parametrize("giro", [0, 90, 180, 270])
def test_lee_fotos_en_cualquier_posicion(girada, giro):
    r = leer(girada(giro))
    assert "DOCUMENTO NACIONAL DE IDENTIDAD" in r.texto and "SOTO LIN" in r.texto and not r.aviso


def test_pdf_escaneado_de_lado_no_prueba_todas_las_posiciones_en_cada_pagina(girada, tmp_path, monkeypatch):
    doc = pymupdf.open()
    for _ in range(3):
        pagina = doc.new_page(width=300, height=420)
        pagina.insert_image(pagina.rect, filename=girada(90))
    doc.save(tmp_path / "e.pdf")
    giros, original = [], pdf_reader._ocr
    monkeypatch.setattr(pdf_reader, "_ocr", lambda p, g, lado: giros.append(g) or original(p, g, lado))
    r = leer(tmp_path / "e.pdf")
    assert r.texto.count("SOTO LIN") == 3 and giros[-4:] == [270] * 4  # las demás van directas


def test_foto_sin_texto_avisa_de_que_lo_ha_intentado(tmp_path):
    imagen = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 400, 300), False)
    imagen.clear_with(200)
    imagen.save(tmp_path / "lisa.png")
    assert "cuatro posiciones" in leer(tmp_path / "lisa.png").aviso


def test_word_excel_y_texto(tmp_path):
    d = docx.Document()
    d.add_paragraph("Contrato de alquiler")
    d.add_table(1, 2).rows[0].cells[1].text = "Renta 700"
    d.add_paragraph("Firmado")
    d.save(tmp_path / "c.docx")
    t = leer(tmp_path / "c.docx").texto
    assert t.index("Contrato") < t.index("Renta 700") < t.index("Firmado")
    libro = openpyxl.Workbook()
    libro.active.append(["Luz", 45.3])
    libro.save(tmp_path / "g.xlsx")
    assert "Luz | 45.3" in leer(tmp_path / "g.xlsx").texto
    (tmp_path / "viejo.txt").write_bytes("Año nuevo".encode("cp1252"))
    assert leer(tmp_path / "viejo.txt").texto == "Año nuevo"
    (tmp_path / "vacio.txt").write_text("")
    assert "No se ha encontrado texto" in leer(tmp_path / "vacio.txt").aviso


@pytest.mark.parametrize("nombre", ["x.pdf", "x.docx", "x.xlsx", "x.png", "x.zip"])
def test_archivos_danados_o_no_admitidos(tmp_path, nombre):
    (tmp_path / nombre).write_bytes(b"esto no es lo que dice ser" * 20)
    with pytest.raises(ErrorGestor):
        leer(tmp_path / nombre)
    assert miniatura(tmp_path / nombre) is None


def test_pdf_con_contrasena(tmp_path):
    ruta = pdf(tmp_path / "p.pdf", encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="y")
    with pytest.raises(ErrorGestor, match="contraseña"):
        leer(ruta)


@pytest.mark.parametrize("con_ruta_corta", [True, False])
def test_ocr_con_el_programa_en_una_carpeta_con_tildes_o_en_chino(girada, tmp_path, monkeypatch, con_ruta_corta):
    """Tesseract no entiende esas rutas, y son las de cualquier usuario de Windows que se llame José o 林美."""
    carpeta = tmp_path / "José 林美" / "tessdata"
    shutil.copytree(pdf_reader.TESSDATA, carpeta)
    monkeypatch.setattr(pdf_reader, "TESSDATA", carpeta)
    monkeypatch.setenv("ProgramData", str(tmp_path / "comun"))
    if not con_ruta_corta:
        monkeypatch.setattr(pdf_reader, "_ruta_corta", str)
    assert "SOTO LIN" in leer(girada(0)).texto
    assert con_ruta_corta or (tmp_path / "comun" / "GestorDocumental" / "tessdata" / "spa.traineddata").is_file()
