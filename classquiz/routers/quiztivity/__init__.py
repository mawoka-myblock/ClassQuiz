# SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0


from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException

from classquiz.auth import get_current_user
from datetime import datetime
from classquiz.db.models import User, QuizTivityInput, QuizTivity, QuizTivityShare, PublicQuizTivityShare
from classquiz.helpers import MAX_UNPACKED_QUIZ_BYTES
from classquiz.routers.quiztivity.shares import router as shares_router

router = APIRouter()

router.include_router(shares_router, prefix="/shares")

MAX_QUIZTIVITY_PAGES = 1000


def check_quiztivity_size(data: QuizTivityInput) -> None:
    """Same limits as a quiz in the editor: the pages are stored as one JSON value."""
    if len(data.pages) > MAX_QUIZTIVITY_PAGES or len(data.model_dump_json()) > MAX_UNPACKED_QUIZ_BYTES:
        raise HTTPException(status_code=413, detail="QuizTivity too large")


@router.post("/create", response_model_exclude={"user": ...})
async def create_quiztivity(data: QuizTivityInput, user: User = Depends(get_current_user)) -> QuizTivity:
    check_quiztivity_size(data)
    quiztivity = QuizTivity.model_validate(
        {**data.model_dump(), "user": user, "id": uuid4(), "created_at": datetime.now()}
    )
    return await quiztivity.save()


@router.get("/{uuid}", response_model_exclude={"user": ...})
async def get_quiztivity(uuid: UUID, user: User = Depends(get_current_user)) -> QuizTivity:
    # Owners only. Everybody else goes through a share, which enforces expiry/revocation.
    quiztivity = await QuizTivity.objects.get_or_none(id=uuid, user=user)
    if quiztivity is None:
        raise HTTPException(status_code=404, detail="QuizTivity not found")
    return quiztivity


@router.put("/{uuid}", response_model_exclude={"user": ...})
async def put_quiztivity(data: QuizTivityInput, uuid: UUID, user: User = Depends(get_current_user)) -> QuizTivity:
    check_quiztivity_size(data)
    quiztivity = await QuizTivity.objects.get_or_none(id=uuid, user=user)
    if quiztivity is None:
        raise HTTPException(status_code=404, detail="QuizTivity not found")
    quiztivity.pages = data.model_dump()["pages"]
    quiztivity.title = data.title
    return await quiztivity.update()


@router.delete("/{uuid}")
async def delete_quiztivity(uuid: UUID, user: User = Depends(get_current_user)):
    quiztivity = await QuizTivity.objects.get_or_none(id=uuid, user=user)
    if quiztivity is None:
        raise HTTPException(status_code=404, detail="QuizTivity not found")
    await quiztivity.delete()


@router.get("/")
async def get_all_quiztivities(user: User = Depends(get_current_user)) -> list[QuizTivity]:
    quiztivities = await QuizTivity.objects.filter(user=user).order_by(QuizTivity.created_at.desc()).all()
    return quiztivities


@router.get("/{uuid}/shares")
async def get_shares(uuid: UUID, user: User = Depends(get_current_user)) -> list[PublicQuizTivityShare]:
    shares = (
        await QuizTivityShare.objects.filter(quiztivity=uuid, user=user).order_by(QuizTivityShare.expire_at.asc()).all()
    )
    resp_shares = []
    for share in shares:
        resp_shares.append(PublicQuizTivityShare.from_db_model(share))
    return resp_shares
