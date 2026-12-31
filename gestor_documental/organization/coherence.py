"""Repaso conjunto de las propuestas: carpetas coherentes y nombres descriptivos.

Es local y determinista: no consulta a la IA ni toca archivos. Lo que el usuario ha escrito no se cambia.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from ..documents.document_reader import LEGIBLES
from ..errors import ErrorOperacion
from ..people.people_manager import TITULAR, palabras_nombre
from .files import validar_nombre
from .library import PENDIENTE, normalizar

PERSONAL, FAMILIA = "01_PERSONAL", "02_FAMILIA"
MAX_NOMBRE = 100
_VACIAS = {"de", "del", "la", "el", "los", "las", "y", "con", "en", "a", "para", "por", "copia"}
# Un trámite sobre un documento no es el documento: «cita previa para renovar el DNI».
_TRAMITES = {"solicitud", "formulario", "cita", "denuncia", "justificante", "tasa", "resguardo", "instrucciones", "guia"}
_SIN_IDENTIFICAR = {"desconocido", "desconocida", "ilegible", "ilegibles", "indeterminado", "identificable"}
_EXTENSIONES = "|".join(sorted({e[1:] for e in LEGIBLES} | {"doc", "xls", "ppt", "pptx", "odt", "ods", "heic", "rtf"}))
_REPETIDAS = re.compile(rf"(\.(?:{_EXTENSIONES})\d*)+$", re.I)
_GENERICAS = set(
    "img image imagen images scan scanned escaneo escaneado escaner scanner documento documentos document doc docs file "
    "archivo fichero foto fotos photo picture pic dsc dscn dscf dcim pxl mvimg whatsapp screenshot captura pantalla "
    "camscanner at de del sin titulo nombre untitled nuevo nueva new copia copy final definitivo definitiva pdf jpg jpeg "
    "png adjunto attachment descarga download informacion info pagina paginas page hoja compressed comprimido am pm "
    "version ver tmp temp".split())


# --- nombres de archivo ---------------------------------------------------------------
def limpiar_nombre(nombre: str) -> str:
    """Quita extensiones repetidas: «guia.pdf0.pdf» → «guia.pdf»."""
    ruta = Path(nombre)
    base = _REPETIDAS.sub("", ruta.stem)
    return f"{base}{ruta.suffix}" if base else nombre


def nombre_claro(nombre: str) -> bool:
    """¿Queda alguna palabra con significado al quitar números, códigos y términos genéricos?"""
    for trozo in normalizar(Path(limpiar_nombre(nombre)).stem.replace("_", " ")).split():
        if len(re.findall(r"\d+", trozo)) > 1 or re.search(r"[a-z]\d+[a-z]", trozo):
            continue  # código, como ae7fb7f6
        letras = re.sub(r"\d", "", trozo)
        if len(letras) >= 3 and letras not in _GENERICAS:
            return True
    return False


def _sin_parentesis(texto: str | None) -> str:
    return " ".join(re.sub(r"\(.*?\)", " ", texto or "").split())


def _recortar(texto: str, maximo: int) -> str:
    return texto if len(texto) <= maximo else texto[:maximo + 1].rsplit(" ", 1)[0]


def nombre_descriptivo(archivo: str, p: dict, persona: str = "") -> str | None:
    """Nombre a partir de la ficha, o None si no hay con qué describirlo."""
    tipo, asunto = _sin_parentesis(p.get("tipo_documental")), _sin_parentesis(p.get("asunto")).split(",")[0]
    if not tipo or _SIN_IDENTIFICAR & set(normalizar(f"{tipo} {asunto}").split()):
        return None
    clase, ruta = clasificar(p), Path(archivo)
    if clase in (IDENTIDAD, CERTIFICADO):
        if clase == IDENTIDAD:
            tipo = clase_identidad(tipo)
        partes = [_recortar(tipo, 50), persona]
    else:
        repetido = set(_claves(tipo)) <= set(_claves(asunto))
        partes = [_recortar(asunto, 60)] if repetido else [_recortar(tipo, 45), _recortar(asunto, 50)]
        if p.get("fecha_documento") and not p.get("fecha_dudosa"):
            partes[0] = f"{p['fecha_documento']} {partes[0]}"
    if re.fullmatch(r"\d{1,3}", ruta.stem):
        partes.append(ruta.stem)  # 01.jpg, 02.jpg…: probablemente páginas; el orden no debe perderse
    base = " - ".join(x for x in partes if x)
    base = " ".join(re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", base).split())[:MAX_NOMBRE].rstrip(". ")
    return f"{base[:1].upper()}{base[1:]}{ruta.suffix}" if base else None


def nombre_usuario(texto: str, archivo: str) -> str:
    """Nombre escrito por el usuario, con la extensión real del archivo."""
    extension, texto = Path(archivo).suffix, texto.strip()
    if not texto.lower().endswith(extension.lower()):
        if _REPETIDAS.search(texto):
            raise ErrorOperacion(f"El nombre debe terminar en {extension}.")
        texto += extension
    if texto == extension:
        raise ErrorOperacion("Escribe un nombre.")
    return validar_nombre(texto)


def nombre_final(archivo: str, p: dict | None) -> str:
    """Con qué nombre se guardará en la biblioteca."""
    return (p or {}).get("nombre") or limpiar_nombre(archivo)


# --- clases con carpeta fija ----------------------------------------------------------
IDENTIDAD, CERTIFICADO = "Identidad", "Certificados"
_FIJAS = {"matrimonio": (f"{FAMILIA}/Matrimonio", "los documentos de matrimonio van juntos"),
          "empadronamiento": ("09_ADMINISTRACION/Empadronamiento", "los empadronamientos van juntos")}


def clase_identidad(tipo: str) -> str:
    palabras = set(normalizar(tipo).split())
    return ("DNI" if "dni" in palabras or {"nacional", "identidad"} <= palabras else
            "NIE" if "nie" in palabras else "Pasaporte" if "pasaporte" in palabras else tipo)


def clasificar(p: dict) -> str | None:
    w = set(normalizar(p.get("tipo_documental") or "").split())
    if w & _TRAMITES:
        return None
    if (w & {"dni", "nie", "pasaporte"} or {"documento", "identidad"} <= w or {"tarjeta", "identidad"} <= w
            or {"tarjeta", "residencia"} <= w or {"permiso", "residencia"} <= w):
        return IDENTIDAD
    if "matrimonio" in w:
        return "matrimonio"
    if "empadronamiento" in w:
        return "empadronamiento"
    if "antecedentes" in w or {"certificado", "nacimiento"} <= w or {"partida", "nacimiento"} <= w:
        return CERTIFICADO
    return None


# --- personas -------------------------------------------------------------------------
def _presentar(nombre: str) -> str:
    """«VEGA LEAL, MARIO» → «Mario Vega Leal»."""
    apellidos, coma, pila = nombre.partition(",")
    nombre = " ".join(f"{pila} {apellidos}".split()) if coma else " ".join(nombre.split())
    return nombre.title() if nombre.isupper() or nombre.islower() else nombre


class Nombres:
    """Decide cuándo dos formas de escribir un nombre son la misma persona."""

    def __init__(self, titular: str, registradas: Iterable[tuple[str, str]], vistos: Iterable[str]):
        self.titular = palabras_nombre(titular)
        self.registradas: dict[frozenset, str | None] = {}
        for forma, nombre in registradas:  # (nombre o alias, nombre principal)
            clave = palabras_nombre(forma)
            # Dos personas con el mismo nombre: no se puede saber cuál es.
            self.registradas[clave] = nombre if self.registradas.get(clave, nombre) == nombre else None
        self.conocidas = {k: v for k, v in self.registradas.items() if k and v}
        for nombre in sorted(vistos, key=lambda n: ("," in n, n.isupper(), n)):
            if clave := palabras_nombre(nombre):
                self.conocidas.setdefault(clave, _presentar(nombre))

    def resolver(self, nombre: str) -> tuple[str, bool]:
        """(nombre principal, si es una suposición). «Mario Vega» es «Mario Vega Leal» si no hay otro posible."""
        clave = palabras_nombre(nombre)
        if clave in self.registradas:
            return self.registradas[clave] or _presentar(nombre), self.registradas[clave] is None
        if len(clave) >= 2:
            mayores = sorted((k for k in self.conocidas if clave < k), key=len)
            if mayores and all(k <= mayores[-1] for k in mayores):
                return self.conocidas[mayores[-1]], True
        return self.conocidas.get(clave) or _presentar(nombre), False

    def es_titular(self, nombre: str) -> tuple[bool, bool]:
        """(es el dueño del programa, si es una suposición)."""
        clave = palabras_nombre(nombre)
        if not self.titular or not clave:
            return False, False
        if clave == self.titular:
            return True, False
        return min(len(clave), len(self.titular)) >= 2 and (clave < self.titular or self.titular < clave), True


# --- repaso conjunto ------------------------------------------------------------------
@dataclass
class Archivado:
    """Documento que ya está en la biblioteca: su carpeta es la que manda."""
    tipo: str | None
    organismo: str | None
    titulares: list[str]
    carpeta: str


@dataclass
class _Grupo:
    tipo: set
    organismo: set
    personas: set
    votos: Counter = field(default_factory=Counter)
    miembros: list[int] = field(default_factory=list)


def _claves(texto: str | None) -> list[str]:
    return [x for x in normalizar(_sin_parentesis(texto)).split() if x not in _VACIAS]


def _parecidos(a: set, b: set) -> bool:
    if not a or not b:
        return False
    return len(a & b) / len(a | b) >= 0.6 or (min(len(a), len(b)) >= 2 and (a <= b or b <= a))


def manuales(p: dict) -> set[str]:
    """Campos que ha escrito el usuario."""
    propios = set(p.get("manual", ()))
    if p.get("carpeta") and p["carpeta"] != p.get("carpeta_ia"):
        propios.add("carpeta")  # propuestas de versiones anteriores
    return propios


def _titulares(p: dict) -> list[str]:
    return [x["nombre"] for x in p.get("personas", ()) if x["rol"] == TITULAR]


def _carpeta_persona(nombre: str, nombres: Nombres, familia: list[str]) -> str:
    for existente in familia:
        if len(palabras_nombre(existente)) >= 2 and nombres.resolver(existente.replace("_", " "))[0] == nombre:
            return f"{FAMILIA}/{existente}"
    return f"{FAMILIA}/{'_'.join(re.findall(r'[^\W_]+', nombre))}"


def _regla(p: dict, nombres: Nombres, familia: list[str]) -> tuple[str, str, bool] | None:
    """(carpeta, explicación, si hay que revisarlo) para las clases con sitio fijo."""
    clase = clasificar(p)
    if clase in _FIJAS:
        return *_FIJAS[clase], False
    if clase is None:
        return None
    titulares = _titulares(p)
    if len(titulares) != 1:
        return PENDIENTE, ("no se sabe de quién es; escribe la persona en la ficha" if not titulares else
                           "tiene varios titulares; elige tú la carpeta"), True
    nombre, supuesta = nombres.resolver(titulares[0])
    propio, dudoso = nombres.es_titular(nombre)
    nota = "los documentos personales van en la carpeta de cada persona"
    if supuesta or (propio and dudoso):
        nota += f"; comprueba que «{titulares[0]}» es {'el titular del programa' if propio else f'«{nombre}»'}"
    base = PERSONAL if propio else _carpeta_persona(nombre, nombres, familia)
    return f"{base}/{clase}", nota, supuesta or (propio and dudoso)


def _agrupar(propuestas: dict[int, dict], archivados: list[Archivado], nombres: Nombres) -> dict[int, str]:
    """Carpeta común para los del mismo tipo, emisor y persona."""
    grupos: list[_Grupo] = []

    def situar(tipo, organismo, titulares, carpeta, peso, miembro=None):
        t, o = set(_claves(tipo)), set(_claves(organismo))
        quien = {nombres.resolver(x)[0] for x in titulares}
        if not t or not o:
            return
        posibles = [g for g in grupos if _parecidos(t, g.tipo) and _parecidos(o, g.organismo)
                    and (g.personas == quien or not quien)]
        exactos = [g for g in posibles if g.personas == quien]
        grupo = exactos[0] if exactos else posibles[0] if len(posibles) == 1 else None
        if grupo is None:
            grupo = _Grupo(t, o, quien)
            grupos.append(grupo)
        if carpeta and carpeta != PENDIENTE:
            grupo.votos[carpeta] += peso
        if miembro is not None:
            grupo.miembros.append(miembro)

    for d in archivados:
        situar(d.tipo, d.organismo, d.titulares, d.carpeta, 1000)
    # Los que no tienen persona van al final, para que se unan a un grupo ya formado.
    for i, p in sorted(propuestas.items(), key=lambda x: (not _titulares(x[1]), x[0])):
        manual = "carpeta" in manuales(p)
        peso = 100 if manual else {"alta": 3, "media": 2}.get(p.get("confianza"), 1)
        situar(p.get("tipo_documental"), p.get("organismo"), _titulares(p),
               p.get("carpeta") if manual else p.get("carpeta_original") or p.get("carpeta"), peso, i)
    salida = {}
    for g in grupos:
        if g.votos:
            elegida = min(g.votos, key=lambda c: (-g.votos[c], len(c), c))
            for i in g.miembros:
                # Sin persona conocida no se mete nada en la carpeta de alguien.
                de_alguien = any(k <= set(normalizar(elegida.replace("_", " ")).split()) for k in nombres.conocidas)
                if _titulares(propuestas[i]) or not de_alguien:
                    salida[i] = elegida
    return salida


def unificar(propuestas: dict[int, tuple[str, dict]], archivados: list[Archivado], titular: str,
             registradas: list[tuple[str, str]], familia: list[str]) -> dict[int, dict]:
    """Recibe {id: (archivo, propuesta)} y devuelve las propuestas revisadas. Repetirlo no cambia nada."""
    vistos = [x["nombre"] for _, p in propuestas.values() for x in p.get("personas", ())]
    nombres = Nombres(titular, registradas, vistos)
    reglas = {i: _regla(p, nombres, familia) for i, (_, p) in propuestas.items()}
    comunes = _agrupar({i: p for i, (_, p) in propuestas.items() if not reglas[i]}, archivados, nombres)
    salida = {}
    for i, (archivo, original) in propuestas.items():
        p = {k: v for k, v in original.items() if k not in ("nota", "revisar")}
        propios = manuales(original)
        if "carpeta" not in propios and (p.get("carpeta") or reglas[i]):
            de_ia = p.pop("carpeta_original", None) or p.get("carpeta")
            carpeta, nota, revisar = reglas[i] or (comunes.get(i, de_ia), "igual que otros documentos parecidos", False)
            p["carpeta"] = p["carpeta_ia"] = carpeta
            if carpeta != de_ia:
                p["nota"] = f"Carpeta unificada: {nota}." + (f" La IA había propuesto {de_ia}." if de_ia else "")
                if de_ia:
                    p["carpeta_original"] = de_ia
            elif revisar:
                p["nota"] = f"Revisa la carpeta: {nota}."
            if revisar:
                p["revisar"] = True
        if "nombre" not in propios:
            p.pop("nombre", None)
            if not nombre_claro(archivo):
                titulares = _titulares(p)
                persona = nombres.resolver(titulares[0])[0] if len(titulares) == 1 else ""
                if nuevo := nombre_descriptivo(archivo, p, persona):
                    p["nombre"] = nuevo
        salida[i] = p
    return salida
