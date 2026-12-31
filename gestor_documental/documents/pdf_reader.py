"""PDF e imágenes con PyMuPDF, incluido el OCR (motor Tesseract integrado)."""
from __future__ import annotations

import filecmp
import os
import re
import shutil
from functools import lru_cache
from pathlib import Path
from threading import Lock

import pymupdf

from ..errors import ErrorGestor

TESSDATA = Path(__file__).resolve().parent.parent / "recursos" / "tessdata"
MAX_PAGINAS_OCR = 10
MAX_PAGINAS = 300
OCR = "OCR_GIRO"  # las lecturas guardadas como «OCR» son de cuando no se probaban los giros: se repiten
LADO_MAXIMO, LADO_PRUEBA = 3500, 1600  # píxeles
POCO_TEXTO, CLARO = 5, 20
IMAGENES = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".webp"}
# Para reconocer texto con sentido: boca abajo o de lado, el OCR también devuelve letras, pero no estas palabras.
_COMUNES = set(
    "que con del los las por para una como esta este sus sobre entre fecha nombre apellidos documento nacional identidad "
    "domicilio lugar nacimiento sexo nacionalidad ley año años ayuntamiento certificado calle numero número hijo hija "
    "padre madre firma total factura importe the and for with this that from name date of".split())
_SILABAS = ("que ent ien cio aci con est ado nte res par men ion ter ida ara tra dad per ici the ing and for ers ati tio "
            "ate ver era nal ona ene ert").split()
_candado = Lock()  # MuPDF no admite varios hilos a la vez
pymupdf.TOOLS.mupdf_display_errors(False)


def _abrir(ruta: Path) -> pymupdf.Document:
    try:
        doc = pymupdf.open(ruta)
    except Exception as e:
        raise ErrorGestor(f"El archivo está dañado o no es del tipo que indica su extensión ({type(e).__name__}).") from e
    if doc.needs_pass:
        doc.close()
        raise ErrorGestor("El PDF está protegido con contraseña.")
    return doc


def _sentido(texto: str) -> int:
    """Cuánto texto reconocible hay; sirve para comparar lecturas de la misma página."""
    palabras = re.findall(r"[^\W\d_]{3,}", texto.lower())
    return (sum(2 for p in palabras if p in _COMUNES)
            + sum(1 for p in palabras if len(p) >= 4 and any(s in p for s in _SILABAS))
            + min(10, texto.count("<<")))  # líneas de lectura mecánica de DNI y pasaportes


def _bien_leido(texto: str) -> bool:
    palabras = len(re.findall(r"[^\W\d_]{3,}", texto))
    # Con mucho texto reconocido basta, aunque el fondo (sellos, tramas de un pasaporte) añada ruido.
    return _sentido(texto) >= min(80, max(20, palabras * 0.35))


def _ruta_corta(ruta: Path) -> str:
    """La forma 8.3 de Windows (C:\\Users\\JOSGAR~1), si el disco la tiene; si no, la misma ruta."""
    if os.name != "nt":
        return str(ruta)
    import ctypes
    hueco = ctypes.create_unicode_buffer(1024)
    return hueco.value if 0 < ctypes.windll.kernel32.GetShortPathNameW(str(ruta), hueco, 1024) < 1024 else str(ruta)


@lru_cache
def carpeta_idiomas(ruta: Path) -> str:
    """Tesseract no abre sus archivos si la ruta lleva tildes o letras chinas, como la de un usuario que se llame José."""
    for candidata in (str(ruta), _ruta_corta(ruta)):
        if candidata.isascii():
            return candidata
    comun = Path(os.environ.get("ProgramData", "C:/ProgramData")) / "GestorDocumental" / "tessdata"
    comun.mkdir(parents=True, exist_ok=True)
    for archivo in ruta.glob("*.traineddata"):
        copia = comun / archivo.name
        if not copia.exists() or not filecmp.cmp(archivo, copia, shallow=False):
            shutil.copyfile(archivo, copia)
    return str(comun)


def _ocr(pagina: pymupdf.Page, giro: int, lado: int) -> str:
    # Una foto puede ser enorme: se limita la resolución para no agotar la memoria.
    escala = min(300 / 72, lado / max(pagina.rect.width, pagina.rect.height))
    imagen = pagina.get_pixmap(matrix=pymupdf.Matrix(escala, escala).prerotate(giro), alpha=False)
    imagen.set_dpi(300, 300)
    with pymupdf.open("pdf", imagen.pdfocr_tobytes(language="spa+eng", tessdata=carpeta_idiomas(TESSDATA))) as leido:
        return leido[0].get_text()


def _ocr_orientado(pagina: pymupdf.Page, giro: int, seguro: bool = False) -> tuple[str, int]:
    """Lee la página en la posición en que mejor se entiende. Devuelve el texto y el giro acertado.

    `giro` es el más probable; `seguro` indica que otra página del documento ya se entendió así.
    """
    # Las posiciones se comparan al mismo tamaño, menor que el de lectura; solo la mejor se lee en grande.
    pruebas = []
    for otro in dict.fromkeys((giro, 270, 90, 180, 0)):
        t = _ocr(pagina, otro, LADO_PRUEBA)
        pruebas.append((_sentido(t), t, otro))
        if _bien_leido(t) or (seguro and otro == giro and _sentido(t) >= CLARO):
            break
    puntos, prueba, mejor = max(pruebas, key=lambda x: x[0])
    if seguro and puntos < POCO_TEXTO:
        return prueba, mejor  # página casi vacía de un documento que ya se entiende: no merece otra lectura
    texto = _ocr(pagina, mejor, LADO_MAXIMO)
    # En fotos pequeñas a veces sale mejor la lectura de prueba.
    return (prueba if puntos > _sentido(texto) else texto), mejor


def leer(ruta: Path) -> tuple[str, str, str]:
    """Devuelve (texto, método, aviso). Solo aplica OCR a las páginas sin texto."""
    with _candado, _abrir(ruta) as doc:
        partes, con_ocr, sin_leer, giro, seguro, entendido = [], 0, 0, 0, False, 0
        for pagina in list(doc.pages(0, min(len(doc), MAX_PAGINAS))):
            texto = pagina.get_text()
            if sum(c.isalnum() for c in texto) < 20 and (pagina.get_images() or not doc.is_pdf):
                if con_ocr < MAX_PAGINAS_OCR:
                    con_ocr += 1
                    # Las páginas de un mismo escaneo suelen estar giradas igual: se empieza por ahí.
                    texto, acertado = _ocr_orientado(pagina, giro, seguro)
                    entendido += _sentido(texto)
                    if _sentido(texto) >= CLARO:  # una página en blanco no dice nada de cómo están las demás
                        giro, seguro = acertado, True
                else:
                    sin_leer += 1
            partes.append(texto)
        sin_leer += max(0, len(doc) - MAX_PAGINAS)
    aviso = f"{sin_leer} páginas no se han leído por el límite de tamaño." if sin_leer else ""
    if con_ocr and con_ocr == len(partes) and entendido < POCO_TEXTO:
        aviso = f"Se ha probado a leerlo en las cuatro posiciones y apenas hay texto. {aviso}".strip()
    return "\n".join(partes), OCR if con_ocr else "TEXTO", aviso


def miniatura(ruta: Path, ancho: int = 420) -> bytes:
    """Primera página como PNG."""
    with _candado, _abrir(ruta) as doc:
        pagina = doc[0]
        escala = ancho / max(1, pagina.rect.width)
        return pagina.get_pixmap(matrix=pymupdf.Matrix(escala, escala), alpha=False).tobytes("png")


def huella(ruta: Path, maximo: int = 4) -> tuple[int, bool, list[str]]:
    """(páginas, si tiene texto propio, aspecto de las primeras páginas).

    Cada página se reduce a 17×16 tonos de gris y se anota dónde baja el brillo de izquierda a derecha:
    resiste compresiones y cambios de tamaño, que alteran los bytes pero no el dibujo.
    """
    with _candado, _abrir(ruta) as doc:
        bits, digital = [], False
        for pagina in list(doc.pages(0, min(len(doc), maximo))):
            digital = digital or (doc.is_pdf and sum(c.isalnum() for c in pagina.get_text()) >= 20)
            matriz = pymupdf.Matrix(136 / max(1, pagina.rect.width), 128 / max(1, pagina.rect.height))
            mapa = pagina.get_pixmap(matrix=matriz, colorspace=pymupdf.csGRAY, alpha=False)
            datos, ancho = mapa.samples, mapa.stride
            if mapa.width < 136 or mapa.height < 128:
                continue
            valor = 0
            for y in range(0, 128, 8):
                fila = [sum(sum(datos[(y + j) * ancho + x:(y + j) * ancho + x + 8]) for j in range(8)) for x in range(0, 136, 8)]
                for izquierda, derecha in zip(fila, fila[1:]):
                    valor = valor << 1 | (izquierda > derecha + 128)
            bits.append(f"{valor:x}")
        return len(doc), digital, bits
