# SPDX-FileCopyrightText: 2026 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0

"""Add score multiplier

QuizQuestion gained an optional `score_multiplier`. Questions are stored as
JSON, so there is no schema change - instead every existing question gets the
neutral multiplier of 1, which keeps the scoring of old quizzes identical to
before. Questions that already carry a multiplier are left untouched.

Revision ID: adfca3b0b619
Revises: 7b1c2d3e4f5a
Create Date: 2026-11-29 16:50:50.240736

"""

import json

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "adfca3b0b619"
down_revision = "7b1c2d3e4f5a"
branch_labels = None
depends_on = None


def _set_multiplier(conn, table: str, value: int | None) -> None:
    rows = conn.execute(sa.text(f"SELECT id, questions FROM {table}")).fetchall()
    for row_id, questions in rows:
        if not questions:
            continue
        if isinstance(questions, str):
            questions = json.loads(questions)
        changed = False
        for question in questions:
            if question.get("type", "ABCD") not in ["ABCD", "RANGE", "TEXT", "ORDER", "CHECK"]:
                continue
            if value is None:
                if "score_multiplier" in question:
                    del question["score_multiplier"]
                    changed = True
            elif "score_multiplier" not in question:
                question["score_multiplier"] = value
                changed = True
        if changed:
            conn.execute(
                sa.text(f"UPDATE {table} SET questions = CAST(:q AS json) WHERE id = :id"),
                {"q": json.dumps(questions), "id": row_id},
            )


def upgrade() -> None:
    _set_multiplier(op.get_bind(), "quiz", 1)


def downgrade() -> None:
    _set_multiplier(op.get_bind(), "quiz", None)
