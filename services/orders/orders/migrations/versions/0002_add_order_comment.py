"""add nullable comment to orders

Совместимое изменение: новое поле допускает NULL, поэтому предыдущая версия
кода (которая о нём не знает) продолжает читать и создавать заказы.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-18
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("orders", sa.Column("comment", sa.String(length=255), nullable=True))


def downgrade() -> None:
    # Внимание: данные из колонки comment будут потеряны.
    op.drop_column("orders", "comment")
