"""Gestión de alarmas: quién las reconoce y las cierra

Revision ID: b7e4c1d2a9f0
Revises: a1c2e3f4b5d6
Create Date: 2026-12-16 08:00:00

"""
import sqlalchemy as sa
from alembic import op

revision = "b7e4c1d2a9f0"
down_revision = "a1c2e3f4b5d6"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "gestion_alarmas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("alarma_id", sa.Integer(), nullable=False),
        sa.Column("accion", sa.String(length=12), nullable=False),
        sa.Column("usuario_id", sa.Integer(), nullable=True),
        sa.Column("usuario_nombre", sa.String(length=50), nullable=False),
        sa.Column("nota", sa.String(length=200), nullable=True),
        sa.Column("registrado_en", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["usuario_id"], ["users._id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("alarma_id", "accion", name="uq_gestion_alarmas_alarma_accion"),
    )
    with op.batch_alter_table("gestion_alarmas", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_gestion_alarmas_alarma_id"), ["alarma_id"], unique=False)


def downgrade():
    with op.batch_alter_table("gestion_alarmas", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_gestion_alarmas_alarma_id"))
    op.drop_table("gestion_alarmas")
