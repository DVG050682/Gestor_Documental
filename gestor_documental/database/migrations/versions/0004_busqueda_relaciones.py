"""Índice de búsqueda, relaciones entre documentos y exclusiones de la IA que se conservan al aprobar."""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "relaciones",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("a_id", sa.Integer, sa.ForeignKey("documentos.id"), nullable=False),
        sa.Column("b_id", sa.Integer, sa.ForeignKey("documentos.id"), nullable=False),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("origen", sa.String(20), nullable=False),
        sa.Column("motivo", sa.Text, nullable=False),
        sa.Column("creada", sa.DateTime, nullable=False),
    )
    op.create_index("ix_relaciones_a_id", "relaciones", ["a_id"])
    op.create_index("ix_relaciones_b_id", "relaciones", ["b_id"])
    op.create_table(
        "revisiones_ia",
        sa.Column("documento_id", sa.Integer, sa.ForeignKey("documentos.id"), primary_key=True),
        sa.Column("creada", sa.DateTime, nullable=False),
    )
    # Se rellena sola a partir de `documentos` y `textos`: se puede vaciar sin perder nada.
    op.execute("CREATE VIRTUAL TABLE busqueda USING fts5(nombre, carpeta, tipo, organismo, asunto, personas, resumen, texto, "
               "firma UNINDEXED, tokenize = 'unicode61 remove_diacritics 2')")
    op.execute("INSERT OR IGNORE INTO descartes (clave, creado) "
               "SELECT DISTINCT 'no_ia|' || sha256, CURRENT_TIMESTAMP || '.000000' FROM entradas WHERE estado = 'EXCLUIDO'")


def downgrade():
    for tabla in ("busqueda", "revisiones_ia", "relaciones"):
        op.drop_table(tabla)
