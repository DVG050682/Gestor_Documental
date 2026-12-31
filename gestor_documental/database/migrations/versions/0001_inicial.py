"""Esquema inicial. No editar: los cambios van en migraciones nuevas."""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "documentos",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("uid", sa.String(32), nullable=False, unique=True),
        sa.Column("nombre_original", sa.Text, nullable=False),
        sa.Column("ruta", sa.Text, nullable=False),
        sa.Column("ruta_previa", sa.Text),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("tamano", sa.Integer, nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("incorporado", sa.DateTime, nullable=False),
        sa.Column("actualizado", sa.DateTime, nullable=False),
    )
    for columna in ("ruta", "sha256", "estado"):
        op.create_index(f"ix_documentos_{columna}", "documentos", [columna])
    op.create_table(
        "lotes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("uid", sa.String(32), nullable=False, unique=True),
        sa.Column("descripcion", sa.Text, nullable=False),
        sa.Column("creado", sa.DateTime, nullable=False),
    )
    op.create_table(
        "operaciones",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("uid", sa.String(32), nullable=False, unique=True),
        sa.Column("lote_id", sa.Integer, sa.ForeignKey("lotes.id")),
        sa.Column("documento_id", sa.Integer, sa.ForeignKey("documentos.id")),
        sa.Column("relacionada_id", sa.Integer, sa.ForeignKey("operaciones.id")),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("origen", sa.Text, nullable=False),
        sa.Column("destino", sa.Text),
        sa.Column("sha256", sa.String(64)),
        sa.Column("tamano", sa.Integer),
        sa.Column("actor", sa.String(50), nullable=False),
        sa.Column("motivo", sa.Text, nullable=False),
        sa.Column("resultado", sa.Text, nullable=False),
        sa.Column("creada", sa.DateTime, nullable=False),
        sa.Column("finalizada", sa.DateTime),
    )
    op.create_index("ix_operaciones_lote_id", "operaciones", ["lote_id"])
    op.create_index("ix_operaciones_estado", "operaciones", ["estado"])
    op.create_index("ix_operaciones_doc_estado", "operaciones", ["documento_id", "estado"])


def downgrade():
    raise NotImplementedError("Para volver atrás, restaura una copia de seguridad.")
