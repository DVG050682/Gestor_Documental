"""Idioma de la pantalla. Lo que se guarda (base de datos, historial, carpetas) sigue siempre en español.

`tr` traduce los textos de la interfaz: tr("Guardar"), tr(t"Quedan {n} archivos").
`mensaje` traduce, al enseñarlos, los que llegan ya redactados del resto del programa o de la base de datos.
"""
from __future__ import annotations

import re
from functools import lru_cache
from string.templatelib import Interpolation, Template, convert

from .textos_interfaz import TEXTOS
from .textos_mensajes import MENSAJES

IDIOMAS = {"es": "Español", "en": "English", "zh": "简体中文"}
_actual = "es"


def poner_idioma(codigo: str) -> str:
    """Un código desconocido deja el español."""
    global _actual
    _actual = codigo if codigo in IDIOMAS else "es"
    return _actual


def idioma() -> str:
    return _actual


def _columna() -> int:
    return 0 if _actual == "en" else 1


def tr(texto: str | Template) -> str:
    if isinstance(texto, str):
        return texto if _actual == "es" or not texto else TEXTOS.get(texto, (texto, texto))[_columna()]
    clave, valores = "", []
    for parte in texto:
        if isinstance(parte, Interpolation):
            clave += f"{{{len(valores)}}}"
            valores.append(format(convert(parte.value, parte.conversion), parte.format_spec))
        else:
            clave += parte
    return _rellenar(tr(clave), valores)


def _rellenar(plantilla: str, valores: list[str]) -> str:
    # De una sola pasada: si un nombre de archivo contiene «{0}», se queda como está.
    return re.sub(r"\{(\d)[*#;@]?\}", lambda m: valores[int(m[1])], plantilla)


# --- mensajes ya redactados -----------------------------------------------------------
_FORMAS = {"#": r"([\d/.,-]+)", "@": "([^:(,.]+)"}
SEPARADORES = ("\n", " · ")


def _preparar():
    exactos, plantillas = {}, []
    for clave, traducciones in MENSAJES.items():
        trozos = re.split(r"\{\d[*#;@]?\}", clave)
        if len(trozos) == 1:
            exactos[clave] = traducciones
            continue
        clases = re.findall(r"\{\d([*#;@]?)\}", clave)
        patron = re.escape(trozos[0]) + "".join(_FORMAS.get(c, "(.+?)") + re.escape(t) for c, t in zip(clases, trozos[1:]))
        plantillas.append((sum(map(len, trozos)), [t for t in trozos if t], re.compile(patron, re.S), clases, traducciones))
    return exactos, sorted(plantillas, key=lambda p: -p[0])  # primero las que más texto fijo tienen


_EXACTOS, _PLANTILLAS = _preparar()


def mensaje(texto: object) -> str:
    """Lo que no se reconoce (nombres, textos del usuario o de la IA) se deja igual."""
    texto = str(texto)
    return texto if _actual == "es" or not texto else _traducir(texto, _columna())


@lru_cache(maxsize=4096)
def _traducir(texto: str, columna: int) -> str:
    if not texto.strip():
        return texto
    # Varios mensajes juntos: por líneas, por « · », por frases y por «; ».
    if any(x in texto for x in SEPARADORES):
        if (r := _plantilla(texto, columna, True)) is not None:
            return r
        separador = next(x for x in SEPARADORES if x in texto)
        return separador.join(_traducir(p, columna) for p in texto.split(separador))
    if (r := _plantilla(texto, columna)) is not None:
        return r
    for corte, union in ((r"(?<=[.»)]) (?=[A-ZÁÉÍÓÚ¿«⚠\d])", " "), ("; ", "; "), (": ", ": ")):
        partes = re.split(corte, texto, maxsplit=1 if corte == ": " else 0)
        if len(partes) > 1:
            return union.join(_traducir(p, columna) for p in partes)
    if texto.endswith(".") and (sin := _traducir(texto[:-1], columna)) != texto[:-1]:
        return sin + (".", "。")[columna]
    return texto


def _plantilla(texto: str, columna: int, compuesto: bool = False) -> str | None:
    """Traducción si el texto entero es un mensaje conocido. Da igual que empiece por mayúscula."""
    for t in dict.fromkeys((texto, texto[0].lower() + texto[1:])):
        r = _EXACTOS[t][columna] if t in _EXACTOS else None
        for _, literales, patron, clases, traducciones in _PLANTILLAS if r is None else ():
            if compuesto and not any(s in x for x in literales for s in SEPARADORES):
                continue
            if all(x in t for x in literales) and (m := patron.fullmatch(t)):
                valores = [_traducir(v, columna) if c in ("*", "@") else "; ".join(_traducir(p, columna) for p in v.split("; "))
                           if c == ";" else v for c, v in zip(clases, m.groups())]
                r = _rellenar(traducciones[columna], valores)
                break
        if r is not None:
            return r if t == texto else r[0].upper() + r[1:]
    return None
