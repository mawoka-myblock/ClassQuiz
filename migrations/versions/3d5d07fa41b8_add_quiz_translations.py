# SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0

"""Add quiz translations

Revision ID: 3d5d07fa41b8
Revises: adfca3b0b619
Create Date: 2026-11-29 18:20:09.027074

"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "3d5d07fa41b8"
down_revision = "adfca3b0b619"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("quiz", sa.Column("translations", sa.JSON(none_as_null=True), autoincrement=False, nullable=True))
    op.add_column(
        "quiz", sa.Column("meta_translations", sa.JSON(none_as_null=True), autoincrement=False, nullable=True)
    )
    op.add_column("quiz", sa.Column("default_language", sa.Text(), autoincrement=False, nullable=True))


def downgrade() -> None:
    op.drop_column("quiz", "translations")
    op.drop_column("quiz", "meta_translations")
    op.drop_column("quiz", "default_language")
