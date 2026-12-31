"""Vencimientos y qué documentos se han mirado ya para encontrarlos."""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "alertas",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("documento_id", sa.Integer, sa.ForeignKey("documentos.id")),
        sa.Column("fecha", sa.Date, nullable=False),
        sa.Column("concepto", sa.Text, nullable=False),
        sa.Column("persona", sa.Text, nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("origen", sa.String(20), nullable=False),
        sa.Column("motivo", sa.Text, nullable=False),
        sa.Column("segura", sa.Boolean, nullable=False),
        sa.Column("clave", sa.Text, nullable=False),
        sa.Column("antelacion", sa.JSON),
        sa.Column("repetir_meses", sa.Integer, nullable=False),
        sa.Column("notas", sa.Text, nullable=False),
        sa.Column("avisado", sa.Integer),
        sa.Column("creada", sa.DateTime, nullable=False),
        sa.Column("actualizada", sa.DateTime, nullable=False),
    )
    op.create_index("ix_alertas_documento_id", "alertas", ["documento_id"])
    op.create_index("ix_alertas_fecha", "alertas", ["fecha"])
    op.create_table(
        "vencimientos_revisados",
        sa.Column("documento_id", sa.Integer, sa.ForeignKey("documentos.id"), primary_key=True),
        sa.Column("firma", sa.Text, nullable=False),
        sa.Column("ia_sha", sa.String(64), nullable=False),
    )


def downgrade():
    op.drop_table("vencimientos_revisados")
    op.drop_table("alertas")
