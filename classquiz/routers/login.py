# SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0


import base64
import enum
import os
import secrets
import urllib.parse
import uuid

import pyotp
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ValidationError

from classquiz.auth import verify_password
from classquiz.config import redis, settings

from classquiz.db.models import User, FidoCredentials
from webauthn import (
    generate_authentication_options,
    options_to_json,
    verify_authentication_response,
    base64url_to_bytes,
)
from webauthn.helpers.structs import (
    PublicKeyCredentialDescriptor,
    UserVerificationRequirement,
    AuthenticationCredential,
)

from classquiz.oauth.authenticate_user import log_user_in

settings = settings()
router = APIRouter()


class StartLoginInput(BaseModel):
    email: str


class StartLoginResponseTypes(enum.Enum):
    PASSWORD = "PASSWORD"
    PASSKEY = "PASSKEY"
    TOTP = "TOTP"
    BACKUP = "BACKUP"


class LoginSession(BaseModel):
    user_id: str
    step_1: set[StartLoginResponseTypes]
    step_2: set[StartLoginResponseTypes]
    webauthn_challenge: str | None = None
    step1_success: bool = False


class StartLoginResponse(BaseModel):
    step_1: set[StartLoginResponseTypes]
    step_2: set[StartLoginResponseTypes]
    session_id: str
    webauthn_data: None | str = None


def verify_webauthn(data, fidocredentialss: list[FidoCredentials], login_session: LoginSession):
    try:
        credential = AuthenticationCredential.model_validate(data)
    except ValidationError:
        print("ValidationError")
        raise HTTPException(401)

    user_cred: FidoCredentials | None = None

    credential.id = base64url_to_bytes(credential.id)
    for cred in fidocredentialss:
        if cred.id == credential.id:
            user_cred = cred
            break
    if user_cred is None:
        print("user_cred not in DB")
        raise HTTPException(401)
    credential.id = base64.urlsafe_b64encode(credential.raw_id).decode("utf-8").replace("=", "")
    credential.response.client_data_json = credential.response.client_data_json
    credential.response.authenticator_data = credential.response.authenticator_data
    credential.response.signature = credential.response.signature
    try:
        verify_authentication_response(
            credential=credential,
            expected_challenge=base64.b64decode(login_session.webauthn_challenge),
            expected_rp_id=urllib.parse.urlparse(settings.root_address).hostname,
            expected_origin=settings.root_address,
            credential_public_key=user_cred.public_key,
            credential_current_sign_count=user_cred.sign_count,
            require_user_verification=False,
        )
        print("logging in...")
        return True
    except Exception as err:
        print(err)
        raise HTTPException(status_code=401)


@router.post("/start")
async def start_login(data: StartLoginInput):
    # An account's username can be set to someone else's email address, and an email can be registered (without
    # verifying it) that equals someone else's username. A single OR query could match two accounts, so a verified
    # email wins over a username. Both lookups always run, so the response time doesn't show which one matched.
    users = User.objects.select_related("fidocredentialss")
    by_email = await users.filter(email=data.email, verified=True).get_or_none()
    by_username = await users.filter(User.username == data.email).get_or_none()
    user = by_email if by_email is not None else by_username
    step_1: set[StartLoginResponseTypes] = set()
    step_2: set[StartLoginResponseTypes] = set()
    webauthn_data = None
    webauthn_challenge = None
    if user is None or not user.verified:
        step_1.add(StartLoginResponseTypes.PASSWORD)
        return StartLoginResponse(step_1=step_1, step_2=step_2, session_id=os.urandom(16).hex(), webauthn_data=None)
    if user.password is not None:
        step_1.add(StartLoginResponseTypes.PASSWORD)
    if len(user.fidocredentialss) > 0:
        if user.require_password is True:
            step_2.add(StartLoginResponseTypes.PASSKEY)
        else:
            step_1.add(StartLoginResponseTypes.PASSKEY)
        webauthn_data = generate_authentication_options(
            rp_id=urllib.parse.urlparse(settings.root_address).hostname,
            allow_credentials=[
                PublicKeyCredentialDescriptor(id=cred.id, type="public-key") for cred in user.fidocredentialss
            ],
            user_verification=UserVerificationRequirement.PREFERRED,
        )
        webauthn_challenge = base64.b64encode(webauthn_data.challenge).decode("utf-8")
        webauthn_data = options_to_json(webauthn_data)
    if user.totp_secret is not None:
        if user.require_password:
            step_2.add(StartLoginResponseTypes.TOTP)
        else:
            step_1.add(StartLoginResponseTypes.TOTP)
    if len(step_1) == 0:
        # No password to pair with (e.g. an OAuth-only account): the remaining
        # factors are the first and only step.
        step_1, step_2 = step_2, set()
    login_session = LoginSession(
        step_1=step_1,
        step_2=step_2,
        user_id=user.id.hex,
        webauthn_challenge=webauthn_challenge,
    )
    session_id = os.urandom(16).hex()
    await redis.set(f"login_session:{session_id}", login_session.model_dump_json(), ex=600)
    return StartLoginResponse(step_1=step_1, step_2=step_2, session_id=session_id, webauthn_data=webauthn_data)


class StepInput(BaseModel):
    auth_type: StartLoginResponseTypes
    data: str | dict


# Guessing limits. An attempt is counted before it is checked, so requests sent
# at the same moment can't share one allowance.
# * A login session allows a few attempts, then it is dropped.
# * TOTP codes also count per account: a 6-digit code can be guessed online.
#   When the account needs a password, a code can only be tried after the
#   correct password, so a stranger can't use this counter to lock the owner out.
#   Passkeys aren't counted per account, as a signature can't be guessed.
MAX_ATTEMPTS_PER_SESSION = 5
MAX_TOTP_ATTEMPTS_PER_USER = 10
TOTP_ATTEMPT_WINDOW_SECONDS = 15 * 60


async def _count_attempt(key: str, window_seconds: int) -> int:
    async with redis.pipeline(transaction=True) as pipe:
        # SET NX + INCR: the window starts with the first attempt.
        pipe.set(key, 0, ex=window_seconds, nx=True)
        pipe.incr(key)
        results = await pipe.execute()
    return int(results[1])


async def _finish_login(session_id: str, user: User, request: Request, response: Response):
    # A login session (and its WebAuthn challenge) may complete only once.
    if not await redis.delete(f"login_session:{session_id}"):
        raise HTTPException(401, detail="wrong credentials")
    await redis.delete(f"login_totp_attempts:{user.id.hex}", f"login_session:{session_id}:attempts")
    return await log_user_in(user, request, response)


async def _factor_succeeded(
    step_id: int, session_id: str, login_session: LoginSession, user: User, request: Request, response: Response
):
    """Advance the login state machine after a factor was verified.

    Step 1 either finishes the login (no second step configured) or records that
    the first step succeeded. Step 2 finishes the login only if step 1 already
    succeeded in this same login session.
    """
    if step_id == 1:
        if len(login_session.step_2) == 0:
            return await _finish_login(session_id, user, request, response)
        login_session.step1_success = True
        await redis.set(f"login_session:{session_id}", login_session.model_dump_json(), ex=600)
        return Response(status_code=202)
    if login_session.step1_success is not True:
        raise HTTPException(401, detail="step 1 not completed")
    return await _finish_login(session_id, user, request, response)


@router.post("/step/{step_id}")
async def step_1_endpoint(session_id: str, data: StepInput, request: Request, response: Response, step_id: int):
    if step_id < 1 or step_id > 2:
        raise HTTPException(status_code=401)
    redis_res = await redis.get(f"login_session:{session_id}")
    if redis_res is None:
        raise HTTPException(401, detail="wrong credentials")
    login_session = LoginSession.model_validate_json(redis_res)
    if step_id == 2 and login_session.step1_success is not True:
        raise HTTPException(401, detail="step 1 not completed")

    if step_id == 1:
        if data.auth_type not in {*login_session.step_1, StartLoginResponseTypes.BACKUP}:
            print("AUTH_TYPE not in data")
            raise HTTPException(401)
    elif data.auth_type not in login_session.step_2:
        print("AUTH_TYPE not in data")
        raise HTTPException(401)
    user = await User.objects.select_related("fidocredentialss").get_or_none(id=uuid.UUID(login_session.user_id))
    if user is None:
        raise HTTPException(401, detail="wrong credentials")
    if await _count_attempt(f"login_session:{session_id}:attempts", 600) > MAX_ATTEMPTS_PER_SESSION:
        await redis.delete(f"login_session:{session_id}")
        raise HTTPException(401, detail="wrong credentials")
    if data.auth_type == StartLoginResponseTypes.PASSWORD:
        if isinstance(data.data, str) and verify_password(data.data, user.password):
            return await _factor_succeeded(step_id, session_id, login_session, user, request, response)
        else:
            print("Wrong Password")
            raise HTTPException(401, detail="wrong credentials")
    elif data.auth_type == StartLoginResponseTypes.PASSKEY:
        verify_webauthn(data=data.data, fidocredentialss=user.fidocredentialss, login_session=login_session)
        return await _factor_succeeded(step_id, session_id, login_session, user, request, response)
    elif data.auth_type == StartLoginResponseTypes.BACKUP:
        # A backup code replaces every other factor, so it is only valid as step 1.
        if step_id == 1 and isinstance(data.data, str) and secrets.compare_digest(user.backup_code, data.data):
            user.backup_code = os.urandom(32).hex()
            await user.update()
            return await _finish_login(session_id, user, request, response)
        else:
            print("Wrong Backup-Code")
            raise HTTPException(status_code=401)
    elif data.auth_type == StartLoginResponseTypes.TOTP:
        attempts = await _count_attempt(f"login_totp_attempts:{user.id.hex}", TOTP_ATTEMPT_WINDOW_SECONDS)
        if attempts > MAX_TOTP_ATTEMPTS_PER_USER:
            raise HTTPException(429, detail="too many attempts, try again later")
        totp = pyotp.TOTP(user.totp_secret)
        if isinstance(data.data, str) and totp.verify(data.data):
            return await _factor_succeeded(step_id, session_id, login_session, user, request, response)
        else:
            raise HTTPException(401, detail="totp wrong")
