# SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0
import enum
import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException, Depends
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import delete, func, insert, not_, select, update

from classquiz.auth import get_current_user
from classquiz.db.models import User, Quiz, Rating

router = APIRouter()


#
@router.get(
    "/user/{user_id}",
    response_model_include={"username", "created_at", "id"},
    response_model=User,
)
async def get_user_by_user_id(user_id: UUID):
    user = await User.objects.get_or_none(id=user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="user not found")
    else:
        return user


@router.get(
    "/quizzes/{user_id}",
    response_model_exclude={"questions", "user_id"},
    response_model=list[Quiz],
)
async def get_quizzes_from_user(user_id: UUID, imported: bool | None = None):
    if imported is None:
        quizzes = await Quiz.objects.all(user_id=user_id, public=True)
    else:
        quizzes = await Quiz.objects.filter(
            (Quiz.imported_from_kahoot == False) | (Quiz.imported_from_kahoot == None)  # noqa
        ).all(user_id=user_id, public=True)
    if len(quizzes) == 0:
        raise HTTPException(status_code=404, detail="no quizzes found")
    else:
        return quizzes


class RateQuizInputType(str, enum.Enum):
    LIKE = "LIKE"
    DISLIKE = "DISLIKE"


class RateQuizInput(BaseModel):
    type: RateQuizInputType


@router.post("/rate/{quiz_id}")
async def rate_quiz(data: RateQuizInput, quiz_id: uuid.UUID, user: User = Depends(get_current_user)):
    positive = data.type == RateQuizInputType.LIKE
    quiz_table = Quiz.ormar_config.table
    rating_table = Rating.ormar_config.table
    async with Quiz.ormar_config.database.get_query_executor(transactional=True) as executor:
        # Locking the quiz row makes ratings of one quiz change and get counted one request at a time.
        # Only the row is locked: the quiz itself is never written back, so an edit can't be undone here.
        quiz_found = await executor.fetch_val(
            select(quiz_table.c.id).where(quiz_table.c.id == quiz_id, quiz_table.c.public.is_(True)).with_for_update()
        )
        if quiz_found is None:
            raise HTTPException(status_code=404, detail="Quiz not found")
        own_ratings = await executor.fetch_all(
            select(rating_table.c.positive).where(rating_table.c.quiz == quiz_id, rating_table.c.user == user.id)
        )
        if [row["positive"] for row in own_ratings] == [positive]:
            raise HTTPException(status_code=409, detail="Rating already submitted")
        # One rating per account: anything the account rated before is replaced.
        await executor.execute(
            delete(rating_table).where(rating_table.c.quiz == quiz_id, rating_table.c.user == user.id)
        )
        await executor.execute(
            insert(rating_table).values(
                id=uuid.uuid4(), user=user.id, positive=positive, quiz=quiz_id, created_at=datetime.now()
            )
        )
        # The counters are counted from the ratings, with each account's latest rating counted once,
        # instead of being added to, so they can't drift from the ratings.
        latest = (
            select(rating_table.c.positive)
            .where(rating_table.c.quiz == quiz_id)
            .distinct(rating_table.c.user)
            .order_by(rating_table.c.user, rating_table.c.created_at.desc())
            .subquery()
        )
        await executor.execute(
            update(quiz_table)
            .where(quiz_table.c.id == quiz_id)
            .values(
                likes=select(func.count()).select_from(latest).where(latest.c.positive).scalar_subquery(),
                dislikes=select(func.count()).select_from(latest).where(not_(latest.c.positive)).scalar_subquery(),
            )
        )
