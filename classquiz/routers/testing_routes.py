# SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0


import secrets

from fastapi import APIRouter, HTTPException
from classquiz.db.models import User
from classquiz.config import settings

settings = settings()

router = APIRouter()


@router.get("/user/{email}")
async def get_user_by_email(email: str, secret_key: str) -> User:
    if not secrets.compare_digest(secret_key.encode("utf-8"), settings.secret_key.encode("utf-8")):
        raise HTTPException(status_code=404, detail="Not found")
    user = await User.objects.get_or_none(email=email)
    if user is None:
        raise HTTPException(status_code=404, detail="Not found")
    return user
