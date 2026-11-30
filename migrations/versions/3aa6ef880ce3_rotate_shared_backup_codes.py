# SPDX-FileCopyrightText: 2026
#
# SPDX-License-Identifier: MPL-2.0

"""rotate shared backup codes

The default of User.backup_code was evaluated once per process, so every
account created by the same API process got the same backup code. Give each
account that shares its code with another account a new one. Codes that users
generated themselves are unique and stay as they are.

Revision ID: 3aa6ef880ce3
Revises: 3d5d07fa41b8
Create Date: 2026-11-30 20:00:00.000000

"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "3aa6ef880ce3"
down_revision = "3d5d07fa41b8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # gen_random_uuid() is built into PostgreSQL 13+ and uses a secure random
    # source; two of them give 64 hex characters, the column's fixed length.
    op.execute("""
        UPDATE users
        SET backup_code = replace(gen_random_uuid()::text, '-', '') || replace(gen_random_uuid()::text, '-', '')
        WHERE backup_code IN (
            SELECT backup_code FROM users GROUP BY backup_code HAVING count(*) > 1
        )
        """)


def downgrade() -> None:
    # The shared codes must not come back.
    pass
