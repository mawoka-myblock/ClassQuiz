# SPDX-FileCopyrightText: 2026 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0


import os
from datetime import datetime

from pydantic import ValidationError

from classquiz.config import redis
from classquiz.db.models import (
    AnswerData,
    AnswerDataList,
    GamePlayer,
    GameSession,
    PlayGame,
    QuizQuestionType,
)
from classquiz.helpers.avatar import get_rnd_avatar_string
from classquiz.socket_server.helpers import (
    check_answer,
    check_captcha,
    has_already_answered,
    time_sync_token,
)
from classquiz.socket_server.session import get_session, save_session

from . import (
    build_question_payload,
    calculate_score,
    generate_final_results,
    player_token_key,
    set_answer,
    sio,
)
from .models import (
    JoinGameData,
    PlayerAvatar,
    RejoinGameData,
    SetAvatarInput,
    SubmitAnswerData,
)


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
    await sio.emit("avatar_updated", await PlayerAvatar.get_all(d.game_pin), room=sid)
    # +++ Time-Sync +++
    encrypted_datetime = time_sync_token(sid)
    await sio.emit("time_sync", encrypted_datetime, room=sid)
    # --- Time-Sync ---
    await sio.enter_room(sid, d.game_pin)

    if game_data.allow_avatars:
        avatar = get_rnd_avatar_string()
        await PlayerAvatar(avatar=avatar, username=session["username"]).save(session["game_pin"])
        # The admin listens on their own room, players on the game room.
        for room in (session["game_pin"], f"admin:{session['game_pin']}"):
            await sio.emit("avatar_updated", {session["username"]: avatar}, room=room)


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
        f"game_session:{session['game_pin']}:{question_index}:answered:{session['username']}",
        "1",
        nx=True,
        ex=7200,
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
async def set_avatar(sid: str, data: dict):
    try:
        session = await get_session(sid, sio)
    except Exception as e:
        print(f"set_avatar: rejecting {sid}, no valid session: {e!r}")
        return
    if "game_pin" not in session or "username" not in session:
        print(f"set_avatar: rejecting {sid}, session is not a player session: {session!r}")
        return
    game_data = await PlayGame.get_from_redis(session["game_pin"])
    if not game_data.allow_avatars:
        print(f"set_avatar: rejecting, avatars are disabled in game {session['game_pin']}")
        return
    try:
        d = SetAvatarInput(**data)
    except ValidationError as e:
        await sio.emit("error", room=sid)
        print(f"set_avatar: invalid input: {e}")
        return
    await PlayerAvatar(avatar=d.avatar, username=session["username"]).save(session["game_pin"])
    # The admin listens on their own room, players on the game room.
    for room in (session["game_pin"], f"admin:{session['game_pin']}"):
        await sio.emit("avatar_updated", {session["username"]: d.avatar}, room=room)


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
    await sio.emit(
        "avatar_updated",
        await PlayerAvatar.get_by_username(d.game_pin, d.username),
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
