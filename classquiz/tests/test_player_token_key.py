# SPDX-FileCopyrightText: 2026 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0

from classquiz.socket_server import player_token_key


def test_player_token_key_cannot_be_reached_through_a_username():
    # A player's connection id is stored under game_session:<pin>:players:<username>
    for username in ("bob:token", "bob", "player_token:bob", ":bob"):
        assert player_token_key("123456", "bob") != f"game_session:123456:players:{username}"


def test_player_token_key_is_per_game_and_player():
    assert player_token_key("123456", "bob") == "game_session:123456:player_token:bob"
    assert player_token_key("123456", "bob") != player_token_key("654321", "bob")
    assert player_token_key("123456", "bob") != player_token_key("123456", "alice")
