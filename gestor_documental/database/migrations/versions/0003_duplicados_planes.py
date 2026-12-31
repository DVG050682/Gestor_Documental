"""Huellas visuales, propuestas descartadas y planes de reorganización."""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "huellas",
        sa.Column("sha256", sa.String(64), primary_key=True),
        sa.Column("paginas", sa.Integer, nullable=False),
        sa.Column("digital", sa.Boolean, nullable=False),
        sa.Column("bits", sa.JSON, nullable=False),
    )
    op.create_table("descartes", sa.Column("clave", sa.Text, primary_key=True), sa.Column("creado", sa.DateTime, nullable=False))
    op.create_table(
        "planes",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("lote_id", sa.Integer, sa.ForeignKey("lotes.id"), nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("quitar_vacias", sa.Boolean, nullable=False),
        sa.Column("creado", sa.DateTime, nullable=False),
    )
    op.create_table(
        "plan_elementos",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("plan_id", sa.Integer, sa.ForeignKey("planes.id"), nullable=False),
        sa.Column("documento_id", sa.Integer, sa.ForeignKey("documentos.id"), nullable=False),
        sa.Column("origen", sa.Text, nullable=False),
        sa.Column("destino", sa.Text, nullable=False),
        sa.Column("motivo", sa.Text, nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("resultado", sa.Text, nullable=False),
    )
    op.create_index("ix_plan_elementos_plan_id", "plan_elementos", ["plan_id"])


def downgrade():
    for tabla in ("plan_elementos", "planes", "descartes", "huellas"):
        op.drop_table(tabla)
