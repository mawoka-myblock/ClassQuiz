# SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0

import uuid
from json import loads
from typing import Union

import ormar

from classquiz.config import redis, settings
from classquiz.db.models import User

settings = settings()


def _cache_key(criteria: str, content: str) -> str:
    # Usernames and emails are chosen by users. Without a prefix, an account
    # named like another Redis key (e.g. "game:<pin>") would overwrite or delete it.
    return f"user_cache:{criteria}:{content}"


async def cache_account(criteria: str, content: str) -> Union[User, None]:
    async def insert_into_redis(usermodel: User, key: str):
        await redis.set(key, usermodel.model_dump_json(), ex=settings.cache_expiry)

    if criteria == "email":
        try:
            res = await User.objects.get(email=content, verified=True)
        except ormar.exceptions.NoMatch:
            return None
        await insert_into_redis(res, _cache_key(criteria, content))
        return res
    elif criteria == "username":
        try:
            res = await User.objects.get(username=content, verified=True)
        except ormar.exceptions.NoMatch:
            return None
        await insert_into_redis(res, _cache_key(criteria, content))
        return res
    elif criteria == "id":
        try:
            res = await User.objects.get(id=uuid.UUID(content), verified=True)
        except ormar.exceptions.NoMatch:
            return None
        await insert_into_redis(res, _cache_key(criteria, content))
        return res
    else:
        return None


async def clear_cache_for_account(user: User):
    await redis.delete(
        _cache_key("email", user.email),
        _cache_key("username", user.username),
        _cache_key("id", str(user.id)),
    )


async def get_from_redis(key: str) -> Union[None, User]:
    user = await redis.get(key)
    if user is None:
        return None
    else:
        return User.model_validate(loads(user))


async def get_cache(criteria: str, content: str) -> User:
    cache = await get_from_redis(_cache_key(criteria, content))
    if cache is not None:
        return cache
    else:
        return await cache_account(criteria, content)
