"""Extracción local de texto. Nada de lo que hay aquí sale del ordenador."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ..errors import ErrorGestor
from . import office_reader, pdf_reader

TEXTO_PLANO = {".txt", ".csv", ".md", ".log", ".tsv"}
LEGIBLES = {".pdf", ".docx", ".xlsx", ".xlsm", *TEXTO_PLANO, *pdf_reader.IMAGENES}
MAX_BYTES = 200 * 1024 * 1024
MAX_TEXTO = 200_000


@dataclass
class Lectura:
    texto: str
    metodo: str
    aviso: str = ""


def leer(ruta: Path) -> Lectura:
    extension, aviso, metodo = ruta.suffix.lower(), "", "TEXTO"
    if extension not in LEGIBLES:
        raise ErrorGestor(f"No se puede leer el contenido de archivos «{extension or 'sin extensión'}». "
                          "Puedes clasificarlo a mano.")
    try:
        if ruta.stat().st_size > MAX_BYTES:
            raise ErrorGestor("El archivo es demasiado grande para leer su contenido.")
        if extension == ".docx":
            texto = office_reader.leer_docx(ruta)
        elif extension in {".xlsx", ".xlsm"}:
            texto, aviso = office_reader.leer_xlsx(ruta)
        elif extension in TEXTO_PLANO:
            with open(ruta, "rb") as f:
                datos = f.read(MAX_TEXTO * 4)
            try:
                texto = datos.decode("utf-16" if datos[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
            except UnicodeDecodeError:
                texto = datos.decode("cp1252", errors="replace")
        else:
            texto, metodo, aviso = pdf_reader.leer(ruta)
    except ErrorGestor:
        raise
    except Exception as e:  # las bibliotecas lanzan de todo ante archivos dañados
        raise ErrorGestor(f"No se ha podido leer el contenido ({type(e).__name__}).") from e
    if len(texto) > MAX_TEXTO:
        texto, aviso = texto[:MAX_TEXTO], f"{aviso} El texto se ha recortado por su longitud.".strip()
    if not texto.strip():
        aviso = f"{aviso} No se ha encontrado texto.".strip()
    return Lectura(texto.replace("\x00", ""), metodo, aviso)


def miniatura(ruta: Path, ancho: int = 420) -> bytes | None:
    if ruta.suffix.lower() in {".pdf", *pdf_reader.IMAGENES}:
        try:
            return pdf_reader.miniatura(ruta, ancho)
        except Exception:
            return None  # la vista previa es un extra: su fallo no debe molestar
    return None


def previa(ruta: Path, ancho: int = 420) -> bytes | str:
    """Imagen de la primera página o, si no es un PDF ni una foto, el principio de su texto."""
    if not ruta.is_file():
        return "El archivo no está en su sitio."
    if imagen := miniatura(ruta, ancho):
        return imagen
    if ruta.suffix.lower() in {".docx", ".xlsx", ".xlsm", *TEXTO_PLANO}:
        try:
            contenido = leer(ruta).texto.strip()
        except ErrorGestor as e:
            return str(e)
        return contenido[:1500] + ("…" if len(contenido) > 1500 else "") or "El archivo está vacío."
    return "No hay vista previa para este archivo. Ábrelo para verlo."
