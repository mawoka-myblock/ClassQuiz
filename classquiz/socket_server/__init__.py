# SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0


import json
import os
import random
from datetime import datetime

import socketio
from cryptography.fernet import InvalidToken

from classquiz.config import redis
from classquiz.db.models import (
    AnswerData,
    PlayGame,
    QuizQuestion,
    QuizQuestionType,
    VotingQuizAnswer,
)
from classquiz.socket_server.helpers import (
    MAX_LATENCY_CREDIT_MS,
    TIME_SYNC_MAX_AGE_SECONDS,
    fernet,
)
from classquiz.socket_server.session import get_session, save_session

from .models import (
    ConnectSessionIdEvent,
    ReturnQuestion,
)

sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins=[])


async def generate_final_results(game_data: PlayGame, game_pin: str) -> dict:
    results = {}
    for i in range(len(game_data.questions)):
        redis_res = await redis.lrange(f"game_session:{game_pin}:{i}", 0, -1)
        if not redis_res:
            continue
        else:
            results[str(i)] = [json.loads(a) for a in redis_res]
    return results


def calculate_score(z: float, t: int) -> int:
    t = t * 1000
    res = (t - z) / t
    return int(res * 1000)


async def set_answer(game_pin: str, q_index: int, data: AnswerData) -> int:
    # Appending is atomic, so concurrent submissions can't overwrite each other
    key = f"game_session:{game_pin}:{q_index}"
    answer_count = await redis.rpush(key, data.model_dump_json())
    await redis.expire(key, 7200)
    return answer_count


def question_for_players(question: QuizQuestion) -> dict:
    """A question as the players may see it: without its solutions."""
    data = question.model_dump()
    if question.type == QuizQuestionType.VOTING:
        data["answers"] = [VotingQuizAnswer(**answer) for answer in data["answers"]]
    elif question.type == QuizQuestionType.TEXT:
        # The answers of a text question are the accepted solutions. Players only get an input field.
        data["answers"] = []
    return ReturnQuestion(**data).model_dump(mode="json")


def build_question_payload(game_data: PlayGame, question_number: int) -> dict:
    question = game_data.questions[int(question_number)]
    order_q_order = []
    if question.type == QuizQuestionType.ORDER:
        question = question.model_copy(deep=True)
        order_q_order = random.sample(
            range(len(question.answers)),
            k=len(question.answers),
        )
        question.answers = [question.answers[i] for i in order_q_order]
    translations: dict[str, dict] = {}
    if game_data.translations is not None:
        for lng, qs in game_data.translations.items():
            tls = qs[question_number]
            if question.type == QuizQuestionType.ORDER:
                tls.answers = [tls.answers[i] for i in order_q_order]
            translations[lng] = question_for_players(tls)

    return {
        "question_index": question_number,
        "question": question_for_players(question),
        "question_translations": translations if len(translations) != 0 else None,
    }


def player_token_key(game_pin: str, username: str) -> str:
    return f"game_session:{game_pin}:player_token:{username}"


@sio.event
async def echo_time_sync(sid: str, data: str):
    try:
        plain = fernet.decrypt(data, ttl=TIME_SYNC_MAX_AGE_SECONDS).decode("utf-8")
    except InvalidToken, TypeError, ValueError:
        return
    token_sid, _, then_dec = plain.partition("|")
    if token_sid != sid:
        return
    session = await get_session(sid, sio)
    if session.get("ping_measured"):
        return
    delta = datetime.now() - datetime.fromisoformat(then_dec)
    session["ping"] = max(0.0, min(MAX_LATENCY_CREDIT_MS, delta.total_seconds() * 1000))
    session["ping_measured"] = True
    await save_session(sid, sio, session)


@sio.event
async def connect(sid: str, _environ, _auth):
    session_id = os.urandom(16).hex()
    sio_session = {"session_id": session_id}
    await sio.save_session(sid, sio_session)
    await sio.emit(
        "session_id",
        ConnectSessionIdEvent(session_id=session_id).model_dump(mode="json"),
        room=sid,
    )


from classquiz.socket_server import admin as _admin_handlers  # noqa: F401, E402
from classquiz.socket_server import player as _player_handlers  # noqa: F401, E402
