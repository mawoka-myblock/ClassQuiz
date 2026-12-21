# SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0


import base64
import gzip
import os
import uuid
from datetime import datetime

import bleach
import ormar
import pydantic
from email_validator import EmailNotValidError, validate_email
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.background import BackgroundTasks
from fastapi.responses import JSONResponse, PlainTextResponse, RedirectResponse
from pydantic import BaseModel

from classquiz import oauth
from classquiz.auth import (
    get_current_user,
    get_password_hash,
    verify_password,
)
from classquiz.cache import clear_cache_for_account
from classquiz.config import meilisearch, redis, settings, storage
from classquiz.db.models import (
    ApiKey,
    Quiz,
    StorageItem,
    UpdatePassword,
    User,
    UserSession,
)
from classquiz.emails import send_forgotten_password_email, send_register_email
from classquiz.helpers.avatar import gzipped_user_avatar
from classquiz.routers.users import twofa, webauthn
from classquiz.storage.errors import DeletionFailedError

settings = settings()
router = APIRouter()

router.include_router(webauthn.router, prefix="/webauthn")
router.include_router(twofa.router, prefix="/2fa")


class RouteUser(pydantic.BaseModel):
    username: str
    password: str
    email: str


async def _revoke_api_keys(user: User) -> None:
    keys = await ApiKey.objects.filter(user=user).all()
    # Database first: a request between the two steps would otherwise find the row and cache the key again.
    await ApiKey.objects.filter(user=user).delete()
    for key in keys:
        await redis.delete(f"apikey:{key.key}")


async def _sign_out_everywhere(user: User) -> None:
    await UserSession.objects.filter(user=user).delete()
    await _revoke_api_keys(user)
    await clear_cache_for_account(user)


router.include_router(oauth.router, tags=["users", "oauth"], prefix="/oauth")


@router.post(
    "/create",
    response_model=User,
    response_model_include={"id": ..., "verified": ..., "email": ...},
)
async def create_user(user: RouteUser, background_task: BackgroundTasks) -> User | JSONResponse:
    if settings.registration_disabled:
        raise HTTPException(status_code=423)
    user: User = User(
        **user.model_dump(),
        id=uuid.uuid4(),
        avatar=gzipped_user_avatar(),
        created_at=datetime.now(),
    )
    try:
        validate_email(user.email)
    except EmailNotValidError as e:
        raise HTTPException(status_code=400, detail=str(e))
    user.verify_key = str(os.urandom(16).hex())
    res = await User.objects.filter((User.email == user.email) | (User.username == user.username)).all()
    if len(res) != 0:
        raise HTTPException(status_code=409, detail="User already exists")

    user.password = get_password_hash(user.password)
    user.username = bleach.clean(user.username, tags=[], strip=True)
    if len(user.username) == 32:
        return JSONResponse({"details": "Username mustn't be 32 characters long"}, 400)
    await user.save()
    if settings.skip_email_verification:
        user.verify_key = None
        user.verified = True
        await user.update()
    else:
        background_task.add_task(send_register_email, user)
    await redis.delete("global_user_count")
    return user


@router.get("/logout")
async def logout(request: Request, response: Response):
    remember_token = request.cookies.get("rememberme_token")
    if remember_token is not None:
        await UserSession.objects.filter(session_key=remember_token).delete()
    response.delete_cookie("access_token")
    response.delete_cookie("expiry")
    response.delete_cookie("rememberme")
    response.delete_cookie("rememberme_token")
    response.status_code = 302
    response.headers["Location"] = "/"
    return response


@router.get("/check")
async def check_token(user: User = Depends(get_current_user)):
    return {"email": user.email}


@router.get("/verify/{verify_key}")
async def verify_user(verify_key: str):
    user = await User.objects.filter(verify_key=verify_key).get_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    user.verified = True
    user.verify_key = None
    await user.update()
    return RedirectResponse(url="/account/login?verified=true")


@router.put("/password/update")
async def change_password(
    password_data: UpdatePassword,
    response: Response,
    user: User = Depends(get_current_user),
):
    if not verify_password(password_data.old_password, user.password):
        raise HTTPException(status_code=400, detail="Incorrect password")
    user.password = get_password_hash(password_data.new_password)
    await user.update()
    await clear_cache_for_account(user)
    await UserSession.objects.filter(user=user).delete()
    await _revoke_api_keys(user)
    response.delete_cookie("access_token")
    response.delete_cookie("expiry")
    response.delete_cookie("rememberme")
    response.delete_cookie("rememberme_token")
    return {"message": "Password updated successfully"}


@router.delete("/signout-everywhere")
async def signout_everywhere(response: Response, user: User = Depends(get_current_user)):
    await _sign_out_everywhere(user)
    response.delete_cookie("access_token")
    response.delete_cookie("expiry")
    response.delete_cookie("rememberme")
    response.delete_cookie("rememberme_token")
    return {"message": "Signout everywhere"}


@router.get(
    "/me",
    response_model_exclude={
        "password",
        "verify_key",
        "usersessions",
        "avatar",
        "quizs",
        "fidocredentialss",
        "backup_code",
        "apikeys",
        "totp_secret",
    },
    response_model=User,
)
async def get_me(user: User = Depends(get_current_user)):
    return user


class ForgotPassword(BaseModel):
    email: str


@router.post("/forgot-password")
async def forgotten_password(forgot_password: ForgotPassword, background_task: BackgroundTasks):
    user = await User.objects.filter(email=forgot_password.email, verified=True).get_or_none()
    if user is not None:
        background_task.add_task(send_forgotten_password_email, email=user.email)
    return {"message": "Password reset email sent"}


class ResetPassword(BaseModel):
    password: str
    token: str


@router.post("/reset-password")
async def reset_password_with_token(reset_password: ResetPassword, response: Response):
    # GETDEL: a reset link works exactly once.
    redis_res = await redis.getdel(f"reset_passwd:{reset_password.token}")
    if redis_res is None:
        raise HTTPException(status_code=400, detail="Invalid token")
    user = await User.objects.filter(id=uuid.UUID(redis_res)).get_or_none()
    if user is None:
        raise HTTPException(status_code=400, detail="Invalid token")
    user.password = get_password_hash(reset_password.password)
    await user.update()
    await _sign_out_everywhere(user)
    response.delete_cookie("access_token")
    response.delete_cookie("expiry")
    response.delete_cookie("rememberme")
    response.delete_cookie("rememberme_token")
    return {"message": "Password updated successfully"}


class PublicUserSession(BaseModel):
    """A session as shown in the account settings. Never includes the session key."""

    id: uuid.UUID
    created_at: datetime | None = None
    last_seen: datetime | None = None
    ip_address: str | None = None
    user_agent: str | None = None


# response_model_exclude on a list applies to the list, not to its items, so the
# old exclude={"session_key", ...} returned every session key. Use an explicit model.
@router.get("/sessions/list", response_model=list[PublicUserSession])
async def list_sessions(user: User = Depends(get_current_user)):
    sessions = await UserSession.objects.filter(user=user).all()
    return [PublicUserSession.model_validate(session, from_attributes=True) for session in sessions]


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: uuid.UUID, user: User = Depends(get_current_user)):
    await UserSession.objects.filter(user=user, id=session_id).delete()
    return {"message": "Session deleted"}


@router.get(
    "/session",
    response_model=UserSession,
    response_model_exclude={"user": ..., "session_key": ..., "quizs": ...},
)
async def get_session(request: Request, user: User = Depends(get_current_user)):
    try:
        session = await UserSession.objects.filter(
            user=user, session_key=request.cookies.get("rememberme_token")
        ).first()
        return session
    except ormar.NoMatch:
        raise HTTPException(status_code=404, detail="Session not found")


class DeleteUserInput(BaseModel):
    password: str


@router.delete("/me")
async def delete_yourself(input_data: DeleteUserInput, user: User = Depends(get_current_user)):
    """Deletes the account: uploaded files, quizzes (incl. the search index),
    API keys, sessions and the user itself. Game results and QuizTivities are
    removed automatically via FK cascade."""
    if not verify_password(input_data.password, user.password):
        raise HTTPException(status_code=400, detail="Incorrect password")

    storage_items = await StorageItem.objects.filter(user=user).all()
    file_names = [item.storage_path for item in storage_items if item.storage_path is not None]
    if file_names:
        try:
            await storage.delete(file_names)
        except DeletionFailedError:
            pass
    await StorageItem.objects.filter(user=user).delete()

    quizzes = await Quiz.objects.filter(user_id=user).all()
    public_quiz_ids = [str(quiz.id) for quiz in quizzes if quiz.public]
    if public_quiz_ids:
        meilisearch.index(settings.meilisearch_index).delete_documents(public_quiz_ids)
    await Quiz.objects.filter(user_id=user).delete()

    for api_key in await ApiKey.objects.filter(user=user).all():
        await redis.delete(f"apikey:{api_key.key}")

    await _sign_out_everywhere(user)
    await user.delete()


@router.get("/avatar", response_class=PlainTextResponse)
async def get_own_avatar(respo: Response, user: User = Depends(get_current_user)):
    respo.headers.append("Content-Type", "image/svg+xml")
    return gzip.decompress(base64.b64decode(user.avatar))


@router.get("/avatar/{user_id}", response_class=PlainTextResponse)
async def get_other_avatar(respo: Response, user_id: uuid.UUID):
    user = await User.objects.filter(id=user_id).get_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    respo.headers.append("Content-Type", "image/svg+xml")
    return gzip.decompress(base64.b64decode(user.avatar))


class InternalAuthData(BaseModel):
    rememberme: str
    jwt: str | None = None


class GetEmailFromJWT(BaseModel):
    jwt: str


@router.post("/api_keys", response_model=ApiKey, response_model_include={"key"})
async def generate_api_key(user: User = Depends(get_current_user)):
    key = ApiKey(key=os.urandom(24).hex(), user=user)
    await key.save()
    return key.model_dump(include={"key"})


class PublicApiKey(BaseModel):
    key: str


@router.get("/api_keys", response_model=list[PublicApiKey])
async def list_api_keys(user: User = Depends(get_current_user)):
    # response_model_include on a list filters the list, not its items, and returned [].
    keys = await ApiKey.objects.filter(user=user).all()
    return [PublicApiKey(key=key.key) for key in keys]


@router.delete("/api_keys")
async def delete_api_key(api_key: str, user: User = Depends(get_current_user)):
    key = await ApiKey.objects.get_or_none(key=api_key, user=user)
    if key is None:
        raise HTTPException(status_code=404, detail="Key not found")
    await redis.delete(f"apikey:{key.key}")
    await key.delete()
