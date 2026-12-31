from __future__ import annotations

import zipfile
from pathlib import Path

from ..errors import ErrorGestor

MAX_DESCOMPRIMIDO = 500 * 1024 * 1024
MAX_FILAS = 2000


def _comprobar(ruta: Path) -> None:
    try:
        with zipfile.ZipFile(ruta) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_DESCOMPRIMIDO:
                raise ErrorGestor("El documento ocupa demasiado al descomprimirse.")
    except zipfile.BadZipFile as e:
        raise ErrorGestor("El documento está dañado o protegido con contraseña.") from e


def leer_docx(ruta: Path) -> str:
    import docx
    from docx.table import Table
    _comprobar(ruta)
    doc = docx.Document(str(ruta))
    partes = [p.text for s in doc.sections for p in s.header.paragraphs]
    for bloque in doc.iter_inner_content():
        if isinstance(bloque, Table):
            partes += [" | ".join(c.text for c in fila.cells) for fila in bloque.rows]
        else:
            partes.append(bloque.text)
    return "\n".join(p for p in partes if p.strip())


def leer_xlsx(ruta: Path) -> tuple[str, str]:
    import openpyxl
    _comprobar(ruta)
    libro = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    partes, aviso = [], ""
    try:
        for hoja in libro.worksheets:
            partes.append(f"[Hoja {hoja.title}]")
            for n, fila in enumerate(hoja.iter_rows(values_only=True)):
                if n >= MAX_FILAS:
                    aviso = f"Solo se han leído las primeras {MAX_FILAS} filas de alguna hoja."
                    break
                valores = [str(v) for v in fila if v is not None]
                if valores:
                    partes.append(" | ".join(valores))
    finally:
        libro.close()
    return "\n".join(partes), aviso
