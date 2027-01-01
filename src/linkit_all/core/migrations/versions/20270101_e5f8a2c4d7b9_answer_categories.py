"""answer_bank.category / .subcategory (AI-defined topic, opt-in via apply.answer_categories)

Revision ID: e5f8a2c4d7b9
Revises: d6a8c0e2f4b5
Create Date: 2027-01-01 10:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e5f8a2c4d7b9"
down_revision: str | None = "d6a8c0e2f4b5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("answer_bank") as batch:
        batch.add_column(sa.Column("category", sa.String(32), nullable=True))
        batch.add_column(sa.Column("subcategory", sa.String(64), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("answer_bank") as batch:
        batch.drop_column("category")
        batch.drop_column("subcategory")
