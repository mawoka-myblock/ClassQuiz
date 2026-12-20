# SPDX-FileCopyrightText: 2026 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0


import json
import os
from datetime import datetime

from pydantic import BaseModel, ValidationError

from classquiz.config import redis
from classquiz.db.models import (
    AnswerData,
    AnswerDataList,
    GamePlayer,
    GameSession,
    PlayGame,
    QuizQuestionType,
)
from classquiz.socket_server import (
    build_question_payload,
    generate_final_results,
    player_token_key,
    sio,
)
from classquiz.socket_server.export_helpers import save_quiz_to_storage
from classquiz.socket_server.models import (
    KickPlayerInput,
    PlayerAvatar,
    RegisterAsAdminData,
)
from classquiz.socket_server.session import get_session, save_session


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
    game_id = d.game_id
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
    game_data = await PlayGame.get_from_redis(game_pin)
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
    await sio.emit("avatar_updated", await PlayerAvatar.get_all(d.game_pin), room=sid)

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
    await sio.emit(
        "registered_as_admin",
        {"game_id": d.game_id, "game": await redis.get(f"game:{d.game_pin}")},
        room=sid,
    )
    await sio.emit("control_visibility", {"visible": False}, room=f"admin:{d.game_pin}")
    session = await get_session(sid, sio)
    session["game_pin"] = d.game_pin
    session["admin"] = True
    session["remote"] = True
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
