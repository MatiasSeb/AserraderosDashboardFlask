"""Umbrales y capacidad por máquina

Revision ID: c3d8e5f1a2b4
Revises: b7e4c1d2a9f0
Create Date: 2026-12-17 01:30:00

"""
import sqlalchemy as sa
from alembic import op

revision = "c3d8e5f1a2b4"
down_revision = "b7e4c1d2a9f0"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "parametros_maquina",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("maquina_id", sa.Integer(), nullable=False),
        sa.Column("clave", sa.String(length=30), nullable=False),
        sa.Column("valor", sa.Float(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("maquina_id", "clave", name="uq_parametros_maquina_clave"),
    )
    with op.batch_alter_table("parametros_maquina", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_parametros_maquina_maquina_id"), ["maquina_id"], unique=False)


def downgrade():
    with op.batch_alter_table("parametros_maquina", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_parametros_maquina_maquina_id"))
    op.drop_table("parametros_maquina")
