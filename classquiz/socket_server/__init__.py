# SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0


import base64
import hashlib
import hmac
import json
import os
import random
from datetime import datetime

import socketio
from cryptography.fernet import Fernet, InvalidToken
from pydantic import BaseModel, ValidationError

from classquiz.config import redis, settings
from classquiz.db.models import (
    AnswerData,
    AnswerDataList,
    GamePlayer,
    GameSession,
    PlayGame,
    QuizQuestion,
    QuizQuestionType,
    VotingQuizAnswer,
)
from classquiz.socket_server.export_helpers import save_quiz_to_storage
from classquiz.socket_server.helpers import (
    check_answer,
    check_captcha,
    has_already_answered,
)
from classquiz.socket_server.session import get_session, save_session

from .models import (
    ConnectSessionIdEvent,
    JoinGameData,
    KickPlayerInput,
    RegisterAsAdminData,
    RejoinGameData,
    ReturnQuestion,
    SubmitAnswerData,
)

sio = socketio.AsyncServer(async_mode="asgi", cors_allowed_origins=[])
settings = settings()


def get_fernet_key() -> bytes:
    hlib = hashlib.sha256()
    hlib.update(settings.secret_key.encode("utf-8"))
    return base64.urlsafe_b64encode(hlib.hexdigest().encode("latin-1")[:32])


fernet = Fernet(get_fernet_key())


# The measured latency is taken off a player's answer time. A client can delay
# its echo on purpose, so the credit is small, measured once per connection, and
# the echoed token has to be the one sent to that connection.
MAX_LATENCY_CREDIT_MS = 300
TIME_SYNC_MAX_AGE_SECONDS = 30


def time_sync_token(sid: str) -> str:
    return fernet.encrypt(f"{sid}|{datetime.now().isoformat()}".encode("utf-8")).decode("utf-8")


async def generate_final_results(game_data: PlayGame, game_pin: str) -> dict:
    results = {}
    for i in range(len(game_data.questions)):
        redis_res = await redis.lrange(f"game_session:{game_pin}:{i}", 0, -1)
        if not redis_res:
            continue
        else:
            results[str(i)] = [json.loads(a) for a in redis_res]
    return results


def is_host_secret(game_data: PlayGame, game_id: str) -> bool:
    # The game_id is the host's secret: only the host's start response and the host's own
    # links carry it, players never get it.
    return hmac.compare_digest(str(game_data.game_id).encode("utf-8"), str(game_id).encode("utf-8"))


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
    # Not under "game_session:<pin>:players:<username>": that key holds a player's connection id,
    # and a player can pick any username, also "<username>:token".
    return f"game_session:{game_pin}:player_token:{username}"


@sio.event
async def rejoin_game(sid: str, data: dict):
    redis_res = await redis.get(f"game:{data['game_pin']}")
    if redis_res is None:
        await sio.emit("game_not_found", room=sid)
        return
    try:
        d = RejoinGameData(**data)
    except ValidationError as e:
        await sio.emit("error", room=sid)
        print(e)
        return
    sid_key = f"game_session:{d.game_pin}:players:{d.username}"
    token_key = player_token_key(d.game_pin, d.username)
    player_token = await redis.get(token_key)
    if player_token is None or player_token != d.player_token:
        await sio.emit("rejoin_failed", room=sid)
        return
    # Refresh the token TTL, so long-lasting games stay recoverable
    await redis.set(token_key, player_token, ex=7200)
    old_sid = await redis.get(sid_key)
    encrypted_datetime = time_sync_token(sid)
    await sio.emit("time_sync", encrypted_datetime, room=sid)
    await redis.set(sid_key, sid, ex=7200)
    if old_sid is not None and old_sid != sid:
        await redis.srem(
            f"game_session:{d.game_pin}:players",
            GamePlayer(username=d.username, sid=old_sid).model_dump_json(),
        )
        await sio.leave_room(old_sid, d.game_pin)
    await redis.sadd(
        f"game_session:{d.game_pin}:players",
        GamePlayer(username=d.username, sid=sid).model_dump_json(),
    )
    game_data = PlayGame.model_validate_json(redis_res)
    session = {
        "game_pin": d.game_pin,
        "username": d.username,
        "sid_custom": sid,
        "admin": False,
    }
    await save_session(sid, sio, session)
    await sio.enter_room(sid, d.game_pin)
    await sio.emit(
        "rejoined_game",
        (game_data.to_player_data(), player_token),
        room=sid,
    )

    if game_data.finished:
        await sio.emit(
            "final_results",
            await generate_final_results(game_data, d.game_pin),
            room=sid,
        )
    elif game_data.current_question >= 0:
        replayed_results = await generate_final_results(game_data, d.game_pin)
        if game_data.question_show:
            sync_range = range(game_data.current_question)
        else:
            sync_range = range(game_data.current_question + 1)
        for i in sync_range:
            if str(i) in replayed_results:
                await sio.emit("score_sync", (replayed_results[str(i)], i), room=sid)
        current_type = game_data.questions[game_data.current_question].type
        if current_type == QuizQuestionType.SLIDE:
            pass
        elif game_data.question_show:
            question_payload = build_question_payload(game_data, game_data.current_question)
            time_q_started = await redis.get(f"game:{d.game_pin}:current_time")
            if time_q_started is not None:
                elapsed_ms = (datetime.now() - datetime.fromisoformat(time_q_started)).total_seconds() * 1000
                total_ms = float(game_data.questions[game_data.current_question].time) * 1000
                question_payload["time_left"] = max(0, round((total_ms - elapsed_ms) / 1000))
            await sio.emit(
                "set_question_number",
                question_payload,
                room=sid,
            )
        else:
            answer_data_list = await AnswerDataList.get_redis_or_empty(d.game_pin, str(game_data.current_question))
            await sio.emit(
                "question_results",
                (answer_data_list.model_dump(), game_data.current_question),
                room=sid,
            )

    if not game_data.finished:
        try:
            game_session = await GameSession.get_from_redis(d.game_pin)
        except Exception:
            game_session = None
        if game_session is not None and not sio.manager.is_connected(game_session.admin, namespace="/"):
            await sio.emit("admin_disconnected", room=sid)


@sio.event
async def join_game(sid: str, data: dict):
    redis_res = await redis.get(f"game:{data['game_pin']}")
    if redis_res is None:
        await sio.emit("game_not_found", room=sid)
        return
    try:
        d = JoinGameData(**data)
    except ValidationError as e:
        await sio.emit("error", room=sid)
        print(e)
        return
    game_data = PlayGame.model_validate_json(redis_res)
    if game_data.started:
        await sio.emit("game_already_started", room=sid)
        return
    # +++ START checking captcha +++
    if game_data.captcha_enabled and d.captcha is not None:
        captcha_res = check_captcha(d.captcha)
        if not captcha_res:
            return
    # --- END checking captcha ---
    if await redis.get(f"game_session:{d.game_pin}:players:{d.username}") is not None:
        await sio.emit("username_already_exists", room=sid)
        return

    # Stable token for player
    player_token = os.urandom(16).hex()

    session = {
        "game_pin": d.game_pin,
        "username": d.username,
        "sid_custom": sid,
        "admin": False,
    }
    await save_session(sid, sio, session)
    await sio.emit(
        "joined_game",
        (game_data.to_player_data(), player_token),
        room=sid,
    )
    await redis.set(f"game_session:{d.game_pin}:players:{d.username}", sid, ex=7200)
    await redis.set(player_token_key(d.game_pin, d.username), player_token, ex=7200)
    await GamePlayer(username=d.username, sid=sid).to_player_stack(d.game_pin)

    if d.custom_field == "":
        d.custom_field = None
    if d.custom_field is not None:
        await redis.hset(
            f"game:{d.game_pin}:players:custom_fields",
            d.username,
            d.custom_field,
        )

    await sio.emit(
        "player_joined",
        {"username": d.username, "sid": sid},
        room=f"admin:{d.game_pin}",
    )
    # +++ Time-Sync +++
    encrypted_datetime = time_sync_token(sid)
    await sio.emit("time_sync", encrypted_datetime, room=sid)
    # --- Time-Sync ---
    await sio.enter_room(sid, d.game_pin)


@sio.event
async def start_game(sid: str, _data: dict):
    session = await get_session(sid, sio)
    if not session["admin"]:
        return
    game_data = await PlayGame.get_from_redis(session["game_pin"])
    game_data.started = True
    await game_data.save(session["game_pin"])
    await redis.delete(f"game_in_lobby:{game_data.user_id.hex}")
    await sio.emit("start_game", room=session["game_pin"])


@sio.event
async def register_as_admin(sid: str, data: dict):
    try:
        d = RegisterAsAdminData(**data)
    except ValidationError as e:
        await sio.emit("error", room=sid)
        print(e)
        return
    game_pin = d.game_pin
    redis_res = await redis.get(f"game:{game_pin}")
    if redis_res is None:
        await sio.emit("game_not_found", room=sid)
        return
    game_data = PlayGame.model_validate_json(redis_res)
    if not is_host_secret(game_data, d.game_id):
        await sio.emit("error", room=sid)
        return
    game_id = str(game_data.game_id)
    if await redis.get(f"game_session:{game_pin}") is not None:
        # only when old admin disconnected
        try:
            old_admin_sid = (await GameSession.get_from_redis(game_pin)).admin
        except Exception:
            old_admin_sid = None
        if old_admin_sid is not None and sio.manager.is_connected(old_admin_sid, namespace="/"):
            await sio.emit("already_registered_as_admin", room=sid)
            return
    await GameSession(admin=sid, game_id=game_id, answers=[]).save(game_pin)
    players = [GamePlayer.model_validate_json(p) for p in await redis.smembers(f"game_session:{game_pin}:players")]
    time_left = None
    if game_data.question_show and game_data.current_question >= 0:
        time_q_started = await redis.get(f"game:{game_pin}:current_time")
        if time_q_started is not None:
            elapsed_ms = (datetime.now() - datetime.fromisoformat(time_q_started)).total_seconds() * 1000
            total_ms = float(game_data.questions[game_data.current_question].time) * 1000
            time_left = max(0, round((total_ms - elapsed_ms) / 1000))
    player_scores = await redis.hgetall(f"game_session:{game_pin}:player_scores")
    if game_data.current_question >= 0:
        current_answers = await redis.lrange(f"game_session:{game_pin}:{game_data.current_question}", 0, -1)
        for a in current_answers:
            answer = AnswerData.model_validate_json(a)
            if answer.username in player_scores:
                player_scores[answer.username] = int(player_scores[answer.username]) - answer.score
    player_scores = {k: int(v) for k, v in player_scores.items()}
    answer_count = None
    if game_data.question_show and game_data.current_question >= 0:
        answer_count = await redis.llen(f"game_session:{game_pin}:{game_data.current_question}")
    await sio.emit(
        "registered_as_admin",
        {
            "game_id": game_id,
            "game": game_data.model_dump(mode="json"),
            "players": [p.model_dump(mode="json") for p in players],
            "time_left": time_left,
            "player_scores": player_scores,
            "answer_count": answer_count,
        },
        room=sid,
    )
    session = {"game_pin": game_pin, "admin": True, "remote": False}
    await save_session(sid, sio, session)
    await sio.enter_room(sid, game_pin)
    await sio.enter_room(sid, f"admin:{d.game_pin}")
    await sio.emit("admin_reconnected", room=game_pin)


@sio.event
async def get_question_results(sid: str, data: dict):
    session = await get_session(sid, sio)
    if not session["admin"]:
        return
    game_pin = session["game_pin"]
    answer_data_list = await AnswerDataList.get_redis_or_empty(game_pin, data["question_number"])
    game_data = await PlayGame.get_from_redis(game_pin)
    game_data.question_show = False
    await game_data.save(game_pin)
    await sio.emit(
        "question_results",
        (answer_data_list.model_dump(mode="json"), int(data["question_number"])),
        room=game_pin,
    )


@sio.event
async def set_question_number(sid: str, data: str):
    # data is just a number (as a str) of the question
    session = await get_session(sid, sio)
    if not session["admin"]:
        return
    game_pin = session["game_pin"]
    game_data = await PlayGame.get_from_redis(session["game_pin"])
    game_data.current_question = int(float(data))
    game_data.question_show = True
    await game_data.save(session["game_pin"])
    await redis.set(f"game:{session['game_pin']}:current_time", datetime.now().isoformat(), ex=7200)
    # For SLIDE-questions only the admin gets the index, the players keep their last screen
    if game_data.questions[int(float(data))].type == QuizQuestionType.SLIDE:
        await sio.emit(
            "set_question_number",
            {
                "question_index": int(float(data)),
            },
            room=sid,
        )
        return
    await sio.emit(
        "set_question_number",
        build_question_payload(game_data, int(float(data))),
        room=game_pin,
    )


@sio.event
async def submit_answer(sid: str, data: dict):
    now = datetime.now()
    try:
        d = SubmitAnswerData(**data)
    except ValidationError as e:
        await sio.emit("error", room=sid)
        print(e)
        return
    d.answer = str(d.answer)
    session = await get_session(sid, sio)
    question_index = int(float(d.question_index))
    game_data = await PlayGame.get_from_redis(session["game_pin"])

    if question_index != game_data.current_question:
        await sio.emit("question_not_active", room=sid)
        return

    already_answered = await has_already_answered(session["game_pin"], question_index, session["username"])
    if already_answered:
        await sio.emit("already_replied", room=sid)
        return

    answer_right, answer = check_answer(game_data, d)
    latency = int(float(session.get("ping", 0)))
    time_q_started = datetime.fromisoformat(await redis.get(f"game:{session['game_pin']}:current_time"))
    diff = (time_q_started - now).total_seconds() * 1000  # - timedelta(milliseconds=latency)
    score = 0
    if answer_right:
        score = calculate_score(
            abs(diff) - latency,
            int(float(game_data.questions[question_index].time)),
        )
        # An answer after the time is up gets no points, but must not cost any either
        score = max(0, min(score, 1000))
        multiplier = game_data.questions[question_index].score_multiplier
        score = score * (multiplier if multiplier is not None else 1)  # include multiplier or set 1 if unavailable
        score = round(score)
    # Two submissions arriving together both pass the check above, so the answer is claimed in one step here
    first_answer = await redis.set(
        f"game_session:{session['game_pin']}:{question_index}:answered:{session['username']}", "1", nx=True, ex=7200
    )
    if not first_answer:
        await sio.emit("already_replied", room=sid)
        return
    await redis.hincrby(f"game_session:{session['game_pin']}:player_scores", session["username"], score)
    answer_data = AnswerData(
        username=session["username"],
        answer=answer,
        right=answer_right,
        time_taken=abs(diff) - latency,
        score=score,
    )
    answer_count = await set_answer(game_pin=session["game_pin"], q_index=question_index, data=answer_data)
    player_count = await redis.scard(f"game_session:{session['game_pin']}:players")
    await sio.emit("player_answer", {}, room=f"admin:{session['game_pin']}")
    if answer_count == player_count:
        game_data = await PlayGame.get_from_redis(session["game_pin"])
        game_data.question_show = False
        await game_data.save(session["game_pin"])
        await sio.emit("everyone_answered", {}, room=session["game_pin"])


@sio.event
async def get_final_results(sid: str, _data: dict):
    session: dict = await get_session(sid, sio)
    if not session["admin"]:
        return
    game_data = await PlayGame.get_from_redis(session["game_pin"])
    results = await generate_final_results(game_data, session["game_pin"])
    game_data.finished = True
    await game_data.save(session["game_pin"])
    await sio.emit("final_results", results, room=session["game_pin"])


@sio.event
async def get_export_token(sid: str):
    session = await get_session(sid, sio)
    if not session["admin"]:
        return
    game_data = await PlayGame.get_from_redis(session["game_pin"])
    results = await generate_final_results(game_data, session["game_pin"])
    token = os.urandom(32).hex()
    await redis.set(f"export_token:{token}", json.dumps(results), ex=7200)
    # The token is only valid for the game it was issued for (see export_quiz_answers).
    await redis.set(f"export_token:{token}:room", session["game_pin"], ex=7200)
    await sio.emit("export_token", token, room=sid)


@sio.event
async def show_solutions(sid: str, _data: dict):
    session: dict = await get_session(sid, sio)
    game_data = await PlayGame.get_from_redis(session["game_pin"])
    if not session["admin"]:
        return
    await sio.emit(
        "solutions",
        game_data.questions[game_data.current_question].model_dump(mode="json"),
        room=session["game_pin"],
    )


@sio.event
async def echo_time_sync(sid: str, data: str):
    try:
        plain = fernet.decrypt(data, ttl=TIME_SYNC_MAX_AGE_SECONDS).decode("utf-8")
    except (InvalidToken, TypeError, ValueError):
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
async def kick_player(sid: str, data: dict):
    try:
        d = KickPlayerInput(**data)
    except ValidationError as e:
        await sio.emit("error", room=sid)
        print(e)
        return

    session: dict = await get_session(sid, sio)
    if not session["admin"]:
        return

    player_sid = await redis.get(f"game_session:{session['game_pin']}:players:{d.username}")
    await redis.delete(player_token_key(session["game_pin"], d.username))
    await redis.srem(
        f"game_session:{session['game_pin']}:players",
        GamePlayer(username=d.username, sid=player_sid).model_dump_json(),
    )
    await sio.leave_room(player_sid, session["game_pin"])
    await sio.emit("kick", room=player_sid)


class _RegisterAsRemoteInput(BaseModel):
    game_pin: str
    game_id: str


@sio.event
async def register_as_remote(sid: str, data: dict):
    try:
        d = _RegisterAsRemoteInput(**data)
    except ValidationError as e:
        await sio.emit("error", room=sid)
        print(e)
        return
    redis_res = await redis.get(f"game:{d.game_pin}")
    if redis_res is None:
        await sio.emit("game_not_found", room=sid)
        return
    if not is_host_secret(PlayGame.model_validate_json(redis_res), d.game_id):
        await sio.emit("error", room=sid)
        return
    await sio.emit(
        "registered_as_admin",
        {"game_id": d.game_id, "game": redis_res},
        room=sid,
    )
    await sio.emit("control_visibility", {"visible": False}, room=f"admin:{d.game_pin}")
    # A new session, like register_as_admin: a fresh connection (the phone) has none stored yet.
    session = {"game_pin": d.game_pin, "admin": True, "remote": True}
    await save_session(sid, sio, session)
    await sio.enter_room(sid, d.game_pin)
    await sio.enter_room(sid, f"admin:{d.game_pin}")


class _SetControlVisibilityInput(BaseModel):
    visible: bool


@sio.event
async def set_control_visibility(sid: str, data: dict):
    try:
        d = _SetControlVisibilityInput(**data)
    except ValidationError as e:
        await sio.emit("error", room=sid)
        print(e)
        return
    session: dict = await get_session(sid, sio)
    if not session.get("admin"):
        return
    await sio.emit(
        "control_visibility",
        {"visible": d.visible},
        room=f"admin:{session['game_pin']}",
    )


@sio.event
async def save_quiz(sid: str):
    session: dict = await get_session(sid, sio)
    if not session["admin"]:
        return
    await save_quiz_to_storage(session["game_pin"])
    await sio.emit("results_saved_successfully", room=sid)


@sio.event
async def leave_game(sid: str):
    try:
        session = await get_session(sid, sio)
    except Exception:
        return
    if session.get("admin"):
        return
    game_pin = session.get("game_pin")
    username = session.get("username")
    if not game_pin or not username:
        return
    await redis.delete(
        f"game_session:{game_pin}:players:{username}",
        player_token_key(game_pin, username),
    )
    await redis.srem(
        f"game_session:{game_pin}:players",
        GamePlayer(username=username, sid=session.get("sid_custom")).model_dump_json(),
    )
    await sio.leave_room(sid, game_pin)
    await sio.emit("player_left", {"username": username}, room=f"admin:{game_pin}")


@sio.event
async def disconnect(sid: str, _reason: str):
    try:
        session = await get_session(sid, sio)
    except Exception:
        return
    if not session.get("admin") or session.get("remote"):
        return
    game_pin = session.get("game_pin")
    if not game_pin:
        return
    try:
        game_data = await PlayGame.get_from_redis(game_pin)
        game_session = await GameSession.get_from_redis(game_pin)
    except Exception:
        return
    if game_data.finished or game_session.admin != sid:
        return
    await sio.emit("admin_disconnected", room=game_pin)


@sio.event
async def connect(sid: str, _environ, _auth):
    session_id = os.urandom(16).hex()
    print("Connection opened with handler")
    sio_session = {"session_id": session_id}
    await sio.save_session(sid, sio_session)
    await sio.emit(
        "session_id",
        ConnectSessionIdEvent(session_id=session_id).model_dump(mode="json"),
        room=sid,
    )
