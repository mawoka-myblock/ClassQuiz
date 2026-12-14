# SPDX-FileCopyrightText: 2026 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0

import uuid

from classquiz.db.models import PlayGame
from classquiz.socket_server import is_host_secret


def _game() -> PlayGame:
    return PlayGame(
        quiz_id=uuid.uuid4(),
        description="",
        user_id=uuid.uuid4(),
        title="Quiz",
        questions=[],
        translations=None,
        default_language=None,
        game_id=uuid.uuid4(),
        game_pin="123456",
    )


def test_only_the_games_own_id_is_accepted():
    game = _game()
    assert is_host_secret(game, str(game.game_id))
    assert not is_host_secret(game, str(uuid.uuid4()))
    assert not is_host_secret(game, "")


def test_players_dont_get_the_host_secret():
    game = _game()
    player_data = game.to_player_data()
    assert "game_id" not in player_data
    assert str(game.game_id) not in str(player_data)
