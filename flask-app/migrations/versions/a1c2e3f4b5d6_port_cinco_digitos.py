"""Puerto de conexión con 5 dígitos

Revision ID: a1c2e3f4b5d6
Revises: 7f3da02e31de
Create Date: 2026-12-15 02:00:00

"""
import sqlalchemy as sa
from alembic import op

revision = "a1c2e3f4b5d6"
down_revision = "7f3da02e31de"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("databases", schema=None) as batch_op:
        batch_op.alter_column(
            "conn_port", existing_type=sa.String(length=4), type_=sa.String(length=5), existing_nullable=False
        )


def downgrade():
    with op.batch_alter_table("databases", schema=None) as batch_op:
        batch_op.alter_column(
            "conn_port", existing_type=sa.String(length=5), type_=sa.String(length=4), existing_nullable=False
        )
