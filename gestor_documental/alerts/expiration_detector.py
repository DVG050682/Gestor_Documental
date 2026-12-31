"""Encuentra vencimientos en el texto de un documento. No usa la IA ni inventa fechas."""
from __future__ import annotations

import hashlib
import re
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta

from ..ai.classifier import tipo_por_lectura_mecanica
from ..organization.library import normalizar

VERSION = "1"  # al cambiar las reglas se vuelven a mirar todos los documentos
MAX_POR_DOCUMENTO = 4
MESES = {m: i for i, m in enumerate(("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
                                     "octubre", "noviembre", "diciembre"), 1)} | {"setiembre": 9}
FECHA = re.compile(
    r"(?<![\d/.-])(?:(?P<a1>(?:19|20)\d\d)[-/.](?P<m1>\d{1,2})[-/.](?P<d1>\d{1,2})"
    r"|(?P<d2>\d{1,2})(?:\s?[-/.]\s?|\s)(?P<m2>\d{1,2})(?:\s?[-/.]\s?|\s)(?P<a2>(?:19|20)\d\d)"
    r"|(?P<d3>\d{1,2})[-/.](?P<m3>\d{1,2})[-/.](?P<a3>\d\d)"
    rf"|(?P<d4>\d{{1,2}})(?:º)?\s+(?:de\s+)?(?P<m4>{'|'.join(MESES)})\s+(?:de[l]?\s+)?(?P<a4>(?:19|20)\d\d))(?![\d/-])", re.I)
# (expresión, si habla sin duda de un final)
CLAVES = [(re.compile(p, re.I), clara) for p, clara in (
    (r"\bfecha\s+(?:de\s+)?(?:caducidad|vencimiento|expiraci[oó]n|fin(?:alizaci[oó]n)?)\b", True),
    (r"\bcaduc(?:a|ar[aá]|idad)\b", True), (r"\bvenc(?:e|er[aá]|imiento)\b", True),
    (r"\bv[aá]lid[oa]s?\s+hasta\b|\bvalidez\s+hasta\b|\bvigente\s+hasta\b", True),
    (r"\bdate\s+of\s+expiry\b|\bexpir(?:y|ation)\s+date\b|\bexpires?\b", True),
    (r"\bpr[oó]xima\s+(?:inspecci[oó]n|revisi[oó]n|cita|renovaci[oó]n)\b", True),
    (r"\bfecha\s+l[ií]mite\b|\b[uú]ltimo\s+d[ií]a\b", True), (r"\bgarant[ií]a\s+hasta\b", True),
    (r"\bvalidez\b|\bvigencia\b|\bduraci[oó]n\b", False), (r"\bfinaliza(?:r[aá])?\b|\bt[eé]rmino\b", False),
    (r"\bplazo\b", False), (r"\brenovaci[oó]n\b", False))]
NUMEROS = {"un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "diez": 10, "quince": 15,
           "veinte": 20, "treinta": 30}
PLAZO = re.compile(r"\b(?P<que>garant[ií]a|validez|vigencia|duraci[oó]n|v[aá]lid[oa]|plazo)\b[^.\n\d]{0,30}?\b"
                   rf"(?P<n>\d{{1,3}}|{'|'.join(NUMEROS)})\s*(?:\(\d+\)\s*)?(?P<u>d[ií]as|mes(?:es)?|años?)\b(?P<h>\s+h[aá]biles)?", re.I)
HORA = re.compile(r"\b(?:[01]?\d|2[0-3])[:.][0-5]\d\b")
GENERALES = ("folleto", "guia", "instrucciones", "formulario", "listado", "presentacion", "manual", "plantilla")
IDENTIDAD = ("dni", "documento nacional de identidad", "pasaporte", "nie", "tie", "permiso de residencia", "tarjeta de residencia",
             "permiso de conducir", "carnet de conducir")
TRAMITES = ("solicitud", "formulario", "justificante", "resguardo", "cita", "instrucciones", "guia", "tasa")  # hablan de uno, no lo son


@dataclass(frozen=True)
class Vencimiento:
    fecha: date
    concepto: str
    motivo: str  # de dónde sale, para poder comprobarlo
    segura: bool = False  # escrita con claridad; si no, hay que revisarla con más cuidado
    clave: str = ""  # identifica el documento físico: dos fotos del mismo DNI dan un solo aviso


def _dia(anio: int, mes: int, dia: int) -> date | None:
    try:
        return date(anio, mes, dia)
    except ValueError:
        return None


def fechas(texto: str) -> list[tuple[int, int, date, bool]]:
    """[(inicio, fin, fecha, si el año tiene cuatro cifras)]"""
    salida = []
    for m in FECHA.finditer(texto):
        g = m.groupdict()
        if g["a1"]:
            d, clara = _dia(int(g["a1"]), int(g["m1"]), int(g["d1"])), True
        elif g["a2"]:
            d, clara = _dia(int(g["a2"]), int(g["m2"]), int(g["d2"])), True
        elif g["a3"]:
            d, clara = _dia(2000 + int(g["a3"]), int(g["m3"]), int(g["d3"])), False
        else:
            d, clara = _dia(int(g["a4"]), MESES[g["m4"].lower()], int(g["d4"])), True
        if d:
            salida.append((m.start(), m.end(), d, clara))
    return salida


def _control(cifras: str) -> str:
    return str(sum(int(c) * (7, 3, 1)[i % 3] for i, c in enumerate(cifras)) % 10)


def lectura_mecanica(texto: str) -> tuple[date, str] | None:
    """(caducidad, clave) de las líneas «<<<» de un DNI o pasaporte, solo si cuadran sus dos dígitos de control."""
    for linea in texto.upper().splitlines():
        junta = re.sub(r"\s", "", linea)
        if "<<" not in junta:
            continue
        for m in re.finditer(r"(?=(\d{6})(\d)([MFX<])(\d{6})(\d))", junta):
            nacimiento, c1, _, caducidad, c2 = m.groups()
            if _control(nacimiento) != c1 or _control(caducidad) != c2:
                continue
            d = _dia(2000 + int(caducidad[:2]), int(caducidad[2:4]), int(caducidad[4:]))
            if d and _dia(2000, int(nacimiento[2:4]), int(nacimiento[4:])):
                return d, "mrz|" + hashlib.sha256(m[0].encode() + "".join(m.groups()).encode()).hexdigest()[:20]
    return None


def es_identidad(tipo: str | None) -> bool:
    t = normalizar(tipo or "")
    return not t.startswith(TRAMITES) and any(f" {x} " in f" {t} " for x in IDENTIDAD)


def _concepto(tipo: str | None, asunto: str | None, frase: str) -> str:
    ficha, dice = f" {normalizar(tipo or '')} {normalizar(asunto or '')} ", f" {normalizar(frase)} "
    del_tipo = f" {normalizar(tipo or '')} "
    for x, nombre in (("pasaporte", "pasaporte"), ("dni", "DNI"), ("documento nacional de identidad", "DNI"), ("nie", "NIE"),
                      ("tie", "TIE"), ("permiso de residencia", "permiso de residencia"),
                      ("tarjeta de residencia", "tarjeta de residencia"), ("permiso de conducir", "permiso de conducir"),
                      ("carnet de conducir", "permiso de conducir")):
        if es_identidad(tipo) and f" {x} " in del_tipo:
            return f"Caducidad de {nombre}"
    if " itv " in ficha or "inspeccion tecnica" in ficha + dice or "proxima inspeccion" in dice:
        return "ITV"
    if " garantia" in dice or " garantia" in ficha:
        return "Fin de garantía"
    if any(x in ficha for x in (" poliza ", " seguro ", " seguros ")):
        return "Renovación de seguro"
    if any(x in del_tipo for x in (" factura", " recibo", " liquidacion")):
        return "Vencimiento de pago"
    if " contrato" in ficha or " arrendamiento " in ficha:
        return "Fin de contrato"
    if "revision" in dice:
        return "Revisión"
    if " cita " in dice:
        return "Cita"
    if " plazo " in dice or "limite" in dice or "ultimo dia" in dice:
        return "Fin de plazo"
    return f"Vencimiento de {(tipo or 'documento').split('(')[0].strip().lower()[:50]}"


def sumar(d: date, n: int, unidad: str, habiles: bool = False) -> date:
    u = normalizar(unidad)
    if u.startswith("dia"):
        if not habiles:
            return d + timedelta(days=n)
        while n:
            d += timedelta(days=1)
            n -= d.weekday() < 5
        return d
    total = d.year * 12 + d.month - 1 + n * (12 if u.startswith("ano") else 1)
    anio, mes = divmod(total, 12)
    return date(anio, mes + 1, min(d.day, monthrange(anio, mes + 1)[1]))


def _trozo(texto: str, inicio: int, fin: int) -> str:
    return " ".join(texto[max(0, inicio):fin].split())[:160]


def detectar(texto: str, metodo: str, tipo: str | None, asunto: str | None, fecha_documento: date | None,
             hoy: date | None = None) -> list[Vencimiento]:
    """Propuestas ordenadas por fecha. Las que se calculan o vienen de un escaneo nunca se dan por seguras."""
    hoy = hoy or date.today()
    mecanica = lectura_mecanica(texto)
    if mecanica:
        d, clave = mecanica
        tipo_leido = tipo if es_identidad(tipo) else tipo_por_lectura_mecanica(texto) or "documento de identidad"
        concepto = _concepto(tipo_leido, "", "")
        return [Vencimiento(d, concepto if concepto.startswith("Caducidad") else "Caducidad de documento de identidad",
                            "Leída de la línea «<<<» del documento; sus dígitos de control son correctos.", True, clave)]
    ocr = metodo.startswith("OCR")
    general = any(normalizar(tipo or "").startswith(x) for x in GENERALES)
    halladas: dict[date, Vencimiento] = {}
    todas = fechas(texto)

    def anotar(v: Vencimiento) -> None:
        # Lo vencido hace tiempo no necesita aviso, salvo en documentos de identidad.
        if not (hoy - timedelta(days=36500 if es_identidad(tipo) else 60)) <= v.fecha <= hoy + timedelta(days=365 * 40):
            return
        if fecha_documento and v.fecha <= fecha_documento:
            return
        if v.fecha not in halladas or v.segura and not halladas[v.fecha].segura:
            halladas[v.fecha] = v

    for patron, clara in CLAVES:
        for m in patron.finditer(texto):
            cerca, fin = [], m.end()
            for i, f, d, completa in todas:
                hueco = texto[fin:i]
                if i < fin or len(hueco) > (45 if not cerca else 15) or re.search(r"\d", hueco) or hueco.count("\n") > 2:
                    if i >= fin:
                        break
                    continue
                cerca.append((d, completa))
                fin = f
            if cerca:
                d, completa = max(cerca)  # «del 10/02/2025 al 09/02/2026»: interesa el final
                trozo = _trozo(texto, m.start() - 10, fin)
                anotar(Vencimiento(d, _concepto(tipo, asunto, trozo), f"El documento dice: «{trozo}»",
                                   clara and completa and not ocr and not general))
    if "cita" in normalizar(tipo or "").split() and not general:
        for i, f, d, completa in todas:
            if HORA.search(texto[f:f + 30]) and d >= hoy:
                anotar(Vencimiento(d, "Cita", f"El documento dice: «{_trozo(texto, i - 20, f + 20)}»"))
    if fecha_documento and not halladas and not general:
        for m in PLAZO.finditer(texto):
            n = int(m["n"]) if m["n"].isdigit() else NUMEROS[m["n"].lower()]
            if not 0 < n <= 400:
                continue
            d = sumar(fecha_documento, n, m["u"], bool(m["h"]))
            trozo = _trozo(texto, m.start(), m.end())
            anotar(Vencimiento(d, _concepto(tipo, asunto, trozo), f"CALCULADA a partir de la fecha del documento "
                               f"({fecha_documento:%d/%m/%Y}) porque dice: «{trozo}»" + (". No tiene en cuenta los festivos" if m["h"] else "")))
    return sorted(halladas.values(), key=lambda v: (not v.segura, v.fecha))[:MAX_POR_DOCUMENTO]
