"""Entender una búsqueda escrita con palabras corrientes, sin conexión y sin coste."""
from __future__ import annotations

import re
from calendar import monthrange
from dataclasses import dataclass, field
from datetime import date, timedelta

from ..organization.library import normalizar
from ..people.people_manager import palabras_nombre

RELEVANCIA, RECIENTE, ANTIGUO = "relevancia", "reciente", "antiguo"
MESES = {m: i for i, m in enumerate(("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
                                     "octubre", "noviembre", "diciembre"), 1)} | {"setiembre": 9}
NUMEROS = {"un": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "doce": 12}
VACIAS = set("""a al algo alguna algun algunos algunas and ano anos aqui archivo archivos asunto aun busca buscar buscame cada como comunicacion comunicaciones con
contra cosa cosas cual cuales cualquier cuando cuanta cuantas cuanto cuantos dame de del desde dia dias documentacion documento
documentos donde e el ella en encuentra ensename entre es esa ese eso esta estan estar este esto fecha fue fueron ha han hasta hay la
las le lo los lista listado mas me mes mi mio mis mostrar muestra muestrame necesito no nos nuestra nuestro o os papel papeles para por
porque que quien quiero reciente recientes referente referentes relacion relacionada relacionadas relacionado relacionados respecto se
ser si sin sobre son su sus tenemos tengo tiene tienen toda todas todo todos tu tus u ultima ultimas ultimo ultimos un una unas unos
ver y ya""".split())
PREGUNTA = re.compile(r"^(?:y |pero )?(?:a |de |en |con |desde |hasta |para |por )?(?:cuando|cuanto|cuanta|cuantos|cuantas|que|quien|quienes|"
                      r"cual|cuales|donde|como)\b")
# Palabras de uso corriente que en los papeles aparecen de otra forma. Cada línea es un grupo.
EQUIVALENTES = [tuple(x.strip() for x in linea.split(",")) for linea in """
coche, vehiculo, automovil, turismo, itv, permiso de circulacion
moto, motocicleta, ciclomotor, vehiculo
luz, electricidad, electrica, energia electrica, iberdrola, endesa, naturgy
gas, gas natural, naturgy
agua, suministro de agua, canal de isabel ii
internet, fibra, telefonia, telecomunicaciones
telefono, movil, telefonia
medico, salud, hospital, clinica, sanitario, doctor, centro de salud, consulta
analitica, analisis clinico, analisis de sangre, laboratorio, hemograma
receta, medicamento, prescripcion
vacuna, vacunacion
nomina, salario, sueldo, recibo de salarios
trabajo, laboral, empleo, empresa
colegio, escuela, escolar, ceip, instituto, educativo, educacion, guarderia
ayuntamiento, municipal, municipio
seguro, poliza, aseguradora
casa, vivienda, piso, inmueble
alquiler, arrendamiento, arrendador, arrendatario
hipoteca, prestamo hipotecario
comunidad, comunidad de propietarios
factura, recibo
recibo, factura
impuesto, tributo, agencia tributaria, hacienda, irpf, declaracion de la renta, ibi
hacienda, agencia tributaria, aeat
banco, bancario, entidad bancaria, extracto
multa, sancion, denuncia
garantia, warranty
dni, documento nacional de identidad, national identity card
pasaporte, passport
nie, permiso de residencia, tarjeta de identidad de extranjero
extranjeria, inmigracion, residencia temporal, nacionalidad
padron, empadronamiento, volante
matrimonio, marriage, boda
nacimiento, birth
antecedentes, penales, policial, police certificate
divorcio, separacion
herencia, testamento, sucesiones
titulo, diploma, certificado academico
caduca, caducidad, vencimiento, validez, valido hasta, expiry
renovar, renovacion, caducidad, vencimiento, validez
viaje, vuelo, billete, reserva
paro, desempleo, sepe
""".strip().splitlines()]


RENOVAR = re.compile(r"\b(?:pendientes? de (?:renovar|renovacion)|(?:por|que hay que|hay que|para) renovar|que (?:caducan|vencen)|"
                     r"a punto de (?:caducar|vencer)|proxim[oa]s? (?:a )?(?:caducar|vencer|vencimientos?)|caducad[oa]s?|vencid[oa]s?)\b")


@dataclass
class Concepto:
    """Una idea de la búsqueda: el documento la cumple con cualquiera de sus formas."""
    palabra: str
    formas: set[str]
    equivalentes: set[str] = field(default_factory=set)
    personas: set[int] = field(default_factory=set)


@dataclass
class Interpretacion:
    conceptos: list[Concepto] = field(default_factory=list)
    desde: date | None = None
    hasta: date | None = None
    orden: str = RELEVANCIA
    pregunta: bool = False
    por_vencer: bool = False  # «pendientes de renovar», «caducados»…

    def explicar(self) -> str:
        partes = [("persona: " if c.personas else "") + c.palabra for c in self.conceptos]
        if self.desde and self.hasta:
            partes.append(f"del {self.desde:%d/%m/%Y} al {self.hasta:%d/%m/%Y}")
        elif self.desde or self.hasta:
            partes.append(f"desde el {self.desde:%d/%m/%Y}" if self.desde else f"hasta el {self.hasta:%d/%m/%Y}")
        if self.por_vencer:
            partes.append("con vencimiento pasado o en los próximos 90 días")
        if self.orden != RELEVANCIA:
            partes.append("primero lo más " + self.orden)
        return " · ".join(partes) or "todos los documentos"


def formas(palabra: str) -> set[str]:
    """Singular, plural y género: «médicas» → medica, medico, medicos…"""
    p = normalizar(palabra)
    if " " in p or len(p) <= 3 or not p.isalpha():
        return {p, p + "s", p + "es", p[:-1] + "ces"} if p.isalpha() and p.endswith("z") else {p}
    bases = {p}
    if p.endswith("ces"):
        bases.add(p[:-3] + "z")
    if p.endswith("es"):
        bases |= {p[:-2], p[:-1]}
    elif p.endswith("s"):
        bases.add(p[:-1])
    salida = set()
    for b in bases:
        salida |= {b, b + "s", b + "es"} if b[-1] != "s" else {b}
        if b[-1] in "ao" and len(b) > 4:
            salida |= {b[:-1] + x for x in ("a", "o", "as", "os")}
        if b[-1] == "z":
            salida.add(b[:-1] + "ces")
    return salida


def equivalentes(palabra: str) -> set[str]:
    propias, salida = formas(palabra), set()
    for grupo in EQUIVALENTES:
        # La primera palabra es la de uso corriente; el resto son las que la sustituyen en los papeles.
        if grupo[0] in propias:
            for otra in grupo[1:]:
                salida |= formas(otra)
    return salida - propias


def concepto(palabra: str) -> Concepto:
    return Concepto(palabra, formas(palabra), equivalentes(palabra))


def _restar_meses(d: date, meses: int) -> date:
    total = d.year * 12 + d.month - 1 - meses
    anio, mes = divmod(total, 12)
    return date(anio, mes + 1, min(d.day, monthrange(anio, mes + 1)[1]))


def _mes(anio: int, mes: int) -> tuple[date, date]:
    return date(anio, mes, 1), date(anio, mes, monthrange(anio, mes)[1])


def _periodo(t: str, hoy: date) -> tuple[str, date | None, date | None]:
    """Quita de la frase la parte que habla de fechas y la devuelve como intervalo."""
    desde = hasta = None
    nombres = "|".join(MESES)

    def quitar(patron: str):
        nonlocal t
        m = re.search(patron, t)
        if m:
            t = f"{t[:m.start()]} {t[m.end():]}"
        return m

    anio = r"((?:19|20)\d\d)"
    if m := quitar(rf"\b(?:entre|desde|de) (?:el )?(?:ano )?{anio} (?:y|a|hasta)(?: el)? (?:ano )?{anio}\b"):
        a, b = sorted((int(m[1]), int(m[2])))
        return t, date(a, 1, 1), date(b, 12, 31)
    if m := quitar(rf"\b(?:del? |el )?(\d{{1,2}}) de ({nombres}) (?:de |del )?{anio}\b"):
        try:
            dia = date(int(m[3]), MESES[m[2]], int(m[1]))
            return t, dia, dia
        except ValueError:  # un día que no existe (30 de febrero): vale el mes, y así se le explica al usuario
            return t, *_mes(int(m[3]), MESES[m[2]])
    if m := quitar(r"\b(?:de |del |de la |de los |de las |en |en el |en la |en los )?ultim[oa]s? "
                   rf"(?:(\d{{1,3}}|{'|'.join(NUMEROS)}) )?(dias?|semanas?|mes|meses|anos?)\b"):
        n = NUMEROS.get(m[1]) or int(m[1] or 1)
        unidad = m[2]
        desde = (hoy - timedelta(days=n * (7 if unidad.startswith("semana") else 1)) if unidad[0] in "ds" else
                 _restar_meses(hoy, min(n, 150) * (12 if unidad.startswith("ano") else 1)))
        return t, desde, hoy
    if quitar(r"\b(?:de |en )?est[ea] ano\b"):
        return t, date(hoy.year, 1, 1), hoy
    if quitar(r"\b(?:de |en )?este mes\b"):
        return t, hoy.replace(day=1), hoy
    if quitar(r"\b(?:de |en )?esta semana\b"):
        return t, hoy - timedelta(days=hoy.weekday()), hoy
    if quitar(r"\b(?:del? |el )?ano pasado\b"):
        return t, date(hoy.year - 1, 1, 1), date(hoy.year - 1, 12, 31)
    if quitar(r"\b(?:del? |el )?mes pasado\b"):
        anterior = _restar_meses(hoy.replace(day=1), 1)
        return t, *_mes(anterior.year, anterior.month)
    if quitar(r"\b(?:de |la )?(?:la )?semana pasada\b"):
        lunes = hoy - timedelta(days=hoy.weekday() + 7)
        return t, lunes, lunes + timedelta(days=6)
    if quitar(r"\b(?:de )?hoy\b"):
        return t, hoy, hoy
    if quitar(r"\b(?:de )?ayer\b"):
        return t, hoy - timedelta(days=1), hoy - timedelta(days=1)
    if m := quitar(rf"\b(?:desde|a partir de|despues de) (?:el )?(?:ano )?{anio}\b"):
        desde = date(int(m[1]) + m[0].startswith("despues"), 1, 1)
    if m := quitar(rf"\b(?:hasta|antes de|anterior(?:es)? a) (?:el )?(?:ano )?{anio}\b"):
        hasta = date(int(m[1]) - (not m[0].startswith("hasta")), 12, 31)
    if desde or hasta:
        return t, desde, hasta
    if m := quitar(rf"\b(?:de |del |en )?({nombres})(?: (?:de |del )?{anio})?\b"):
        mes = MESES[m[1]]
        return t, *_mes(int(m[2]) if m[2] else hoy.year - (mes > hoy.month), mes)
    if m := quitar(rf"\b(?:de |del |en |ano |del ano )?{anio}\b"):
        if int(m[1]) <= hoy.year + 1:
            return t, date(int(m[1]), 1, 1), date(int(m[1]), 12, 31)
        t += f" {m[1]}"
    return t, None, None


def _personas(palabras: list[str], personas: list[tuple[int, str]]) -> list[Concepto]:
    """Reconoce nombres aunque estén incompletos. «Mario» sirve para todos los que se llamen así."""
    salida, quedan = [], set(palabras)
    corrientes = {f for grupo in EQUIVALENTES for f in formas(grupo[0])}
    nombres = [(i, palabras_nombre(forma)) for i, forma in personas]
    while quedan:
        comunes = {}
        for i, nombre in nombres:
            iguales = nombre & quedan
            # «Luz» sola se toma por el recibo, no por una persona; «Luz Pérez», por la persona.
            if iguales and not (len(iguales) == 1 and iguales <= corrientes):
                comunes[i] = max(comunes.get(i, frozenset()), iguales, key=len)
        if not comunes:
            break
        mejor = max(comunes.values(), key=len)
        ids = {i for i, c in comunes.items() if c == mejor}
        orden = [p for p in palabras if p in mejor]
        salida.append(Concepto(" ".join(p.capitalize() for p in orden), {" ".join(orden)}, personas=ids))
        quedan -= mejor
    return salida


def interpretar(frase: str, personas: list[tuple[int, str]], hoy: date | None = None) -> Interpretacion:
    """`personas`: (id, nombre o alias)."""
    hoy = hoy or date.today()
    t = normalizar(frase)
    r = Interpretacion(pregunta="?" in frase or bool(PREGUNTA.match(t)))
    if not r.pregunta and RENOVAR.search(t):
        r.por_vencer, t = True, RENOVAR.sub(" ", t)
    t, r.desde, r.hasta = _periodo(t, hoy)
    if re.search(r"\bultim[oa]s?\b|\brecientes?\b", t):
        r.orden = RECIENTE
    elif re.search(r"\bmas antigu[oa]s?\b|^(?:el |la |mi |los |las )?primer[oa]?s?\b", t):
        r.orden, t = ANTIGUO, re.sub(r"\bmas antigu[oa]s?\b|\bprimer[oa]?s?\b", " ", t)
    palabras = [p for p in dict.fromkeys(t.split()) if p not in VACIAS and (len(p) > 1 or p.isdigit())]
    gente = _personas(palabras, personas)
    usadas = {p for c in gente for f in c.formas for p in f.split()}
    r.conceptos = gente + [concepto(p) for p in palabras if p not in usadas]
    return r
