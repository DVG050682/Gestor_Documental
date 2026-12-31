"""Metadatos, bandeja de entrada, análisis de IA y personas."""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    for nombre, tipo in (("tipo_documental", sa.Text), ("organismo", sa.Text), ("asunto", sa.Text),
                         ("resumen", sa.Text), ("fecha_documento", sa.Date)):
        op.add_column("documentos", sa.Column(nombre, tipo))
    op.create_index("ix_documentos_fecha_documento", "documentos", ["fecha_documento"])
    op.create_table(
        "entradas",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("ruta", sa.Text, nullable=False, unique=True),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("tamano", sa.Integer, nullable=False),
        sa.Column("mtime_ns", sa.Integer, nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("propuesta", sa.JSON),
        sa.Column("aviso", sa.Text, nullable=False),
    )
    op.create_index("ix_entradas_sha256", "entradas", ["sha256"])
    op.create_table(
        "textos",
        sa.Column("sha256", sa.String(64), primary_key=True),
        sa.Column("texto", sa.Text, nullable=False),
        sa.Column("metodo", sa.String(20), nullable=False),
        sa.Column("aviso", sa.Text, nullable=False),
    )
    op.create_table(
        "analisis",
        sa.Column("sha256", sa.String(64), primary_key=True),
        sa.Column("proveedor", sa.String(30), nullable=False),
        sa.Column("modelo", sa.Text, nullable=False),
        sa.Column("datos", sa.JSON, nullable=False),
        sa.Column("creado", sa.DateTime, nullable=False),
    )
    op.create_table(
        "consultas_ia",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("creada", sa.DateTime, nullable=False),
        sa.Column("proveedor", sa.String(30), nullable=False),
        sa.Column("modelo", sa.Text, nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("caracteres", sa.Integer, nullable=False),
        sa.Column("tokens_entrada", sa.Integer),
        sa.Column("tokens_salida", sa.Integer),
        sa.Column("coste", sa.Float, nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("error", sa.Text, nullable=False),
    )
    op.create_index("ix_consultas_ia_creada", "consultas_ia", ["creada"])
    op.create_table(
        "decisiones",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("creada", sa.DateTime, nullable=False),
        sa.Column("tipo_documental", sa.Text),
        sa.Column("organismo", sa.Text),
        sa.Column("carpeta_propuesta", sa.Text, nullable=False),
        sa.Column("carpeta_final", sa.Text, nullable=False),
    )
    op.create_table(
        "personas",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("uid", sa.String(32), nullable=False, unique=True),
        sa.Column("nombre", sa.Text, nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("fusionada_en_id", sa.Integer, sa.ForeignKey("personas.id")),
        sa.Column("similar_a_id", sa.Integer, sa.ForeignKey("personas.id")),
        sa.Column("creada", sa.DateTime, nullable=False),
    )
    op.create_table(
        "persona_alias",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("persona_id", sa.Integer, sa.ForeignKey("personas.id"), nullable=False),
        sa.Column("alias", sa.Text, nullable=False),
    )
    op.create_index("ix_persona_alias_persona_id", "persona_alias", ["persona_id"])
    op.create_table(
        "persona_relaciones",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("persona_id", sa.Integer, sa.ForeignKey("personas.id"), nullable=False),
        sa.Column("otra_id", sa.Integer, sa.ForeignKey("personas.id"), nullable=False),
        sa.Column("tipo", sa.Text, nullable=False),
    )
    op.create_index("ix_persona_relaciones_persona_id", "persona_relaciones", ["persona_id"])
    op.create_index("ix_persona_relaciones_otra_id", "persona_relaciones", ["otra_id"])
    op.create_table(
        "documento_personas",
        sa.Column("documento_id", sa.Integer, sa.ForeignKey("documentos.id"), primary_key=True),
        sa.Column("persona_id", sa.Integer, sa.ForeignKey("personas.id"), primary_key=True),
        sa.Column("rol", sa.String(20), nullable=False),
    )
    op.create_index("ix_documento_personas_persona_id", "documento_personas", ["persona_id"])


def downgrade():
    raise NotImplementedError("Para volver atrás, restaura una copia de seguridad.")
