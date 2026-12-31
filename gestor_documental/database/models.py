"""Modelo de datos. Las rutas de la biblioteca se guardan relativas («bib://...»)."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import JSON, Float, ForeignKey, Index, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def ahora() -> datetime:
    """UTC sin zona, que es como se guarda en SQLite."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def nuevo_uid() -> str:
    return uuid.uuid4().hex


class Base(DeclarativeBase):
    pass


class EstadoDoc:
    ACTIVO = "ACTIVO"
    PAPELERA = "PAPELERA"
    RETIRADO = "RETIRADO"  # devuelto fuera de la biblioteca al deshacer
    ELIMINADO = "ELIMINADO"
    FALTANTE = "FALTANTE"  # registrado, pero el archivo ya no está en el disco


class TipoOp:
    INCORPORACION = "INCORPORACION"
    COPIA = "COPIA"
    MOVIMIENTO = "MOVIMIENTO"
    PAPELERA = "PAPELERA"
    RESTAURACION = "RESTAURACION"
    REVERSION = "REVERSION"
    ELIMINACION = "ELIMINACION"
    REGISTRO = "REGISTRO"  # archivo ya existente añadido al índice
    REUBICACION = "REUBICACION"  # movido por el usuario fuera del programa
    ACTUALIZACION = "ACTUALIZACION"  # contenido editado fuera del programa
    MIGRACION = "MIGRACION"
    AUSENCIA = "AUSENCIA"  # el archivo desapareció fuera del programa
    REAPARICION = "REAPARICION"
    CARPETA = "CARPETA"  # carpeta vacía retirada al reorganizar
    EDICION = "EDICION"  # corrección de datos; el archivo no cambia

    SOLO_DATOS = (AUSENCIA, REAPARICION, EDICION)
    REVERSIBLES = (INCORPORACION, COPIA, MOVIMIENTO, PAPELERA, RESTAURACION)


class EstadoOp:
    REGISTRADA = "REGISTRADA"
    COPIADA = "COPIADA"  # copia temporal completa y verificada
    PUBLICADA = "PUBLICADA"  # copia con su nombre definitivo; original aún presente
    COMPLETADA = "COMPLETADA"
    FALLIDA = "FALLIDA"  # no tuvo efecto: el original sigue en su sitio
    REVERTIDA = "REVERTIDA"
    REVISION = "REVISION"  # el disco no permite decidir con seguridad

    PENDIENTES = (REGISTRADA, COPIADA, PUBLICADA)


class Documento(Base):
    __tablename__ = "documentos"
    id: Mapped[int] = mapped_column(primary_key=True)
    uid: Mapped[str] = mapped_column(String(32), unique=True, default=nuevo_uid)
    nombre_original: Mapped[str] = mapped_column(Text)
    ruta: Mapped[str] = mapped_column(Text, index=True)
    ruta_previa: Mapped[str | None] = mapped_column(Text)  # dónde estaba antes de la papelera
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    tamano: Mapped[int]
    estado: Mapped[str] = mapped_column(String(20), index=True, default=EstadoDoc.ACTIVO)
    incorporado: Mapped[datetime] = mapped_column(default=ahora)
    tipo_documental: Mapped[str | None] = mapped_column(Text)
    organismo: Mapped[str | None] = mapped_column(Text)
    asunto: Mapped[str | None] = mapped_column(Text)
    resumen: Mapped[str | None] = mapped_column(Text)
    fecha_documento: Mapped[date | None] = mapped_column(index=True)
    actualizado: Mapped[datetime] = mapped_column(default=ahora, onupdate=ahora)


class Lote(Base):
    __tablename__ = "lotes"
    id: Mapped[int] = mapped_column(primary_key=True)
    uid: Mapped[str] = mapped_column(String(32), unique=True, default=nuevo_uid)
    descripcion: Mapped[str] = mapped_column(Text)
    creado: Mapped[datetime] = mapped_column(default=ahora)


class Operacion(Base):
    __tablename__ = "operaciones"
    __table_args__ = (Index("ix_operaciones_doc_estado", "documento_id", "estado"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    uid: Mapped[str] = mapped_column(String(32), unique=True, default=nuevo_uid)
    lote_id: Mapped[int | None] = mapped_column(ForeignKey("lotes.id"), index=True)
    documento_id: Mapped[int | None] = mapped_column(ForeignKey("documentos.id"))
    relacionada_id: Mapped[int | None] = mapped_column(ForeignKey("operaciones.id"))
    tipo: Mapped[str] = mapped_column(String(20))
    estado: Mapped[str] = mapped_column(String(20), index=True, default=EstadoOp.REGISTRADA)
    origen: Mapped[str] = mapped_column(Text)
    destino: Mapped[str | None] = mapped_column(Text)
    sha256: Mapped[str | None] = mapped_column(String(64))
    tamano: Mapped[int | None]
    actor: Mapped[str] = mapped_column(String(50), default="usuario")
    motivo: Mapped[str] = mapped_column(Text, default="")
    resultado: Mapped[str] = mapped_column(Text, default="")
    creada: Mapped[datetime] = mapped_column(default=ahora)
    finalizada: Mapped[datetime | None]


class EstadoEntrada:
    NUEVO = "NUEVO"
    ANALIZADO = "ANALIZADO"
    ERROR = "ERROR"
    EXCLUIDO = "EXCLUIDO"  # no se envía a la IA
    POSPUESTO = "POSPUESTO"
    RECHAZADO = "RECHAZADO"
    INCORPORADO = "INCORPORADO"  # su contenido ya está en la biblioteca


class Entrada(Base):
    """Archivo visto en la carpeta de origen."""
    __tablename__ = "entradas"
    id: Mapped[int] = mapped_column(primary_key=True)
    ruta: Mapped[str] = mapped_column(Text, unique=True)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    tamano: Mapped[int]
    mtime_ns: Mapped[int]
    estado: Mapped[str] = mapped_column(String(20), default=EstadoEntrada.NUEVO)
    propuesta: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    aviso: Mapped[str] = mapped_column(Text, default="")


class TextoExtraido(Base):
    __tablename__ = "textos"
    sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    texto: Mapped[str] = mapped_column(Text)
    metodo: Mapped[str] = mapped_column(String(20))
    aviso: Mapped[str] = mapped_column(Text, default="")


class Analisis(Base):
    """Caché: un resultado por contenido; no se repite la consulta si no se pide."""
    __tablename__ = "analisis"
    sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    proveedor: Mapped[str] = mapped_column(String(30))
    modelo: Mapped[str] = mapped_column(Text)
    datos: Mapped[dict] = mapped_column(JSON)
    creado: Mapped[datetime] = mapped_column(default=ahora)


class ConsultaIA(Base):
    """Registro de envíos a la nube. No guarda el contenido enviado."""
    __tablename__ = "consultas_ia"
    id: Mapped[int] = mapped_column(primary_key=True)
    creada: Mapped[datetime] = mapped_column(default=ahora, index=True)
    proveedor: Mapped[str] = mapped_column(String(30))
    modelo: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64))
    caracteres: Mapped[int]
    tokens_entrada: Mapped[int | None]
    tokens_salida: Mapped[int | None]
    coste: Mapped[float] = mapped_column(Float)  # USD; estimado hasta conocer el consumo real
    estado: Mapped[str] = mapped_column(String(20), default="EN_CURSO")
    error: Mapped[str] = mapped_column(Text, default="")


class Decision(Base):
    """Lo que propuso la IA y lo que decidió el usuario."""
    __tablename__ = "decisiones"
    id: Mapped[int] = mapped_column(primary_key=True)
    creada: Mapped[datetime] = mapped_column(default=ahora)
    tipo_documental: Mapped[str | None] = mapped_column(Text)
    organismo: Mapped[str | None] = mapped_column(Text)
    carpeta_propuesta: Mapped[str] = mapped_column(Text)
    carpeta_final: Mapped[str] = mapped_column(Text)


class EstadoPersona:
    PROPUESTA = "PROPUESTA"
    CONFIRMADA = "CONFIRMADA"
    FUSIONADA = "FUSIONADA"


class Persona(Base):
    __tablename__ = "personas"
    id: Mapped[int] = mapped_column(primary_key=True)
    uid: Mapped[str] = mapped_column(String(32), unique=True, default=nuevo_uid)
    nombre: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(20), default=EstadoPersona.PROPUESTA)
    fusionada_en_id: Mapped[int | None] = mapped_column(ForeignKey("personas.id"))
    similar_a_id: Mapped[int | None] = mapped_column(ForeignKey("personas.id"))
    creada: Mapped[datetime] = mapped_column(default=ahora)


class PersonaAlias(Base):
    __tablename__ = "persona_alias"
    id: Mapped[int] = mapped_column(primary_key=True)
    persona_id: Mapped[int] = mapped_column(ForeignKey("personas.id"), index=True)
    alias: Mapped[str] = mapped_column(Text)


class PersonaRelacion(Base):
    __tablename__ = "persona_relaciones"
    id: Mapped[int] = mapped_column(primary_key=True)
    persona_id: Mapped[int] = mapped_column(ForeignKey("personas.id"), index=True)
    otra_id: Mapped[int] = mapped_column(ForeignKey("personas.id"), index=True)
    tipo: Mapped[str] = mapped_column(Text)


class DocumentoPersona(Base):
    __tablename__ = "documento_personas"
    documento_id: Mapped[int] = mapped_column(ForeignKey("documentos.id"), primary_key=True)
    persona_id: Mapped[int] = mapped_column(ForeignKey("personas.id"), primary_key=True, index=True)
    rol: Mapped[str] = mapped_column(String(20))


class Huella(Base):
    """Aspecto de las primeras páginas, para reconocer otra copia del mismo escaneo."""
    __tablename__ = "huellas"
    sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    paginas: Mapped[int]
    digital: Mapped[bool]  # tiene texto propio: se compara por texto, no por aspecto
    bits: Mapped[list] = mapped_column(JSON)


class Descarte(Base):
    """Propuestas que el usuario no quiere volver a ver."""
    __tablename__ = "descartes"
    clave: Mapped[str] = mapped_column(Text, primary_key=True)
    creado: Mapped[datetime] = mapped_column(default=ahora)


class EstadoPlan:
    EN_CURSO = "EN_CURSO"  # si aparece al arrancar, quedó a medias
    COMPLETADO = "COMPLETADO"
    REVERTIDO = "REVERTIDO"
    CERRADO = "CERRADO"  # el usuario decidió dejarlo a medias


class EstadoElemento:
    PENDIENTE = "PENDIENTE"
    HECHO = "HECHO"
    ERROR = "ERROR"


class Plan(Base):
    __tablename__ = "planes"
    id: Mapped[int] = mapped_column(primary_key=True)
    lote_id: Mapped[int] = mapped_column(ForeignKey("lotes.id"))
    estado: Mapped[str] = mapped_column(String(20), default=EstadoPlan.EN_CURSO)
    quitar_vacias: Mapped[bool]
    creado: Mapped[datetime] = mapped_column(default=ahora)


class PlanElemento(Base):
    __tablename__ = "plan_elementos"
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("planes.id"), index=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("documentos.id"))
    origen: Mapped[str] = mapped_column(Text)
    destino: Mapped[str] = mapped_column(Text)
    motivo: Mapped[str] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(20), default=EstadoElemento.PENDIENTE)
    resultado: Mapped[str] = mapped_column(Text, default="")


class TipoRelacion:
    VERSION = "VERSION"  # b es una versión posterior de a
    RELACION = "RELACION"  # mismo asunto, documentos independientes


class EstadoRelacion:
    PROPUESTA = "PROPUESTA"
    CONFIRMADA = "CONFIRMADA"
    RECHAZADA = "RECHAZADA"  # se guarda para no volver a proponerla


class Relacion(Base):
    __tablename__ = "relaciones"
    id: Mapped[int] = mapped_column(primary_key=True)
    a_id: Mapped[int] = mapped_column(ForeignKey("documentos.id"), index=True)
    b_id: Mapped[int] = mapped_column(ForeignKey("documentos.id"), index=True)
    tipo: Mapped[str] = mapped_column(String(20))
    estado: Mapped[str] = mapped_column(String(20), default=EstadoRelacion.PROPUESTA)
    origen: Mapped[str] = mapped_column(String(20))  # PROGRAMA, IA o USUARIO
    motivo: Mapped[str] = mapped_column(Text, default="")
    creada: Mapped[datetime] = mapped_column(default=ahora)


class RevisionIA(Base):
    """Documentos cuyas relaciones ya ha buscado la IA: no se vuelven a pagar."""
    __tablename__ = "revisiones_ia"
    documento_id: Mapped[int] = mapped_column(ForeignKey("documentos.id"), primary_key=True)
    creada: Mapped[datetime] = mapped_column(default=ahora)


class EstadoAlerta:
    PENDIENTE = "PENDIENTE"  # propuesta: no avisa hasta que el usuario la confirma
    CONFIRMADA = "CONFIRMADA"
    RESUELTA = "RESUELTA"
    CANCELADA = "CANCELADA"  # se guarda para no volver a proponerla

    ACTIVAS = (PENDIENTE, CONFIRMADA)


class Alerta(Base):
    __tablename__ = "alertas"
    id: Mapped[int] = mapped_column(primary_key=True)
    documento_id: Mapped[int | None] = mapped_column(ForeignKey("documentos.id"), index=True)
    fecha: Mapped[date] = mapped_column(index=True)
    concepto: Mapped[str] = mapped_column(Text)
    persona: Mapped[str] = mapped_column(Text, default="")  # vacío: los titulares del documento
    estado: Mapped[str] = mapped_column(String(20), default=EstadoAlerta.PENDIENTE)
    origen: Mapped[str] = mapped_column(String(20))  # PROGRAMA, IA o USUARIO
    motivo: Mapped[str] = mapped_column(Text, default="")
    segura: Mapped[bool] = mapped_column(default=False)
    clave: Mapped[str] = mapped_column(Text, default="")
    antelacion: Mapped[list | None] = mapped_column(JSON(none_as_null=True))  # días; None: la de Configuración
    repetir_meses: Mapped[int] = mapped_column(default=0)
    notas: Mapped[str] = mapped_column(Text, default="")
    avisado: Mapped[int | None]  # antelación del último aviso enseñado; -1, ya vencida
    creada: Mapped[datetime] = mapped_column(default=ahora)
    actualizada: Mapped[datetime] = mapped_column(default=ahora, onupdate=ahora)


class VencimientoRevisado(Base):
    __tablename__ = "vencimientos_revisados"
    documento_id: Mapped[int] = mapped_column(ForeignKey("documentos.id"), primary_key=True)
    firma: Mapped[str] = mapped_column(Text, default="")
    ia_sha: Mapped[str] = mapped_column(String(64), default="")  # contenido ya enviado a la IA: no se vuelve a pagar
