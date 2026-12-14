<!--
SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->

# Socket.IO-Client-Docs

## Main structure

### Admin

1. The admin emits the `register_as_admin`-event with the `game_pin` and `game_id`
2. Then he should receive the `registered_as_admin`-event and is successfully registered as an admin, but he could also
   receive the self-explaining `already_registered_as_admin`, which means, that an admin already exists.
   The `registered_as_admin`-event contains the quiz.
3. If players join, the `player_joined`-event will be emitted with the username of the user who joined
4. The admin can now set the index of the question which should be shown on the player-screen with
   the `set_question_number`-event.
5. Now, the admin can emit the `get_question_results`-event to show the results of the question-index which is sent with
   this event, on the screen of the users and on its own.
6. The response of the `get_question_results`-event is the `question_results`-event, containing the results.

> Note: Most of these events require some kind of data.

### Player
TODO

#### Rejoining (e.g. after a page refresh or a connection drop)

When a player joins with `join_game`, the server generates a random rejoin-token and returns
it as the second argument of the `joined_game`-event (first argument being the quiz data).
The client has to persist it (e.g. in a cookie), together with the username and game-pin.
Later, when the client establishes a *new* socket connection (page refresh, network drop),
it emits `rejoin_game` with `{player_token, username, game_pin}`. The server then:

1. sends `game_not_found` if the game doesn't exist (anymore)
2. sends `rejoin_failed` if no matching token is known for that game. The client should
   clear the stored session, then the player can join again via `join_game`
3. on success: sends `time_sync` and `rejoined_game` (same arguments as `joined_game`),
   puts the player back into the game room and replays the current game state:
   - `score_sync` (once per past question, as `(answers, question_index)`) so the
     client can rebuild the score totals of everything that happened before the
     rejoin. While the current question is still open, its results are not part
     of this - they arrive via `question_results` once the admin shows them
   - `set_question_number` when a question is currently being answered. The payload
     additionally contains `time_left` (seconds), so the client can start its timer at
     the remaining time instead of the full duration
   - `question_results` (as `(answers, question_index)`) when the current question
     is already closed but its results page wasn't shown yet
   - `final_results` when the game is already over. Contains the answers of all
     questions (keyed by question index), including each answer's score - clients
     should rebuild their score display from this instead of relying on scores
     accumulated locally before the rejoin

The `question_results`-event always carries the question index as its second
argument (also for the regular live emission), so clients can recognize repeated
emissions of the same question (rejoin replay + the admin's "show results" click)
and avoid counting a question's scores twice.

Note: joining with `join_game` after the game has started is refused with
`game_already_started`, only rejoins with a valid token work afterwards.

#### Leaving

A player can leave the game anytime by emitting `leave_game` (without a payload).
The server then deletes the player's sid- and token-keys (the username becomes free
for future joins), removes the player from the player-set and sends `player_left`
(with the username) to the admin.

#### Host disappearance and return

When the connection of the admin drops (and the game isn't finished yet), the server
emits `admin_disconnected` to the game room. The game state stays intact, but clients
should inform their user that nobody is advancing the game anymore and offer a way to
leave. Players who (re-)join while the host is already gone also receive
`admin_disconnected` directly, so they know why nothing is happening.

The admin can come back (e.g. after a page refresh): `register_as_admin` takes over
the registration when the previously registered admin's connection is gone (only a
still-connected admin blocks registration with `already_registered_as_admin`). The
`registered_as_admin`-payload contains the full game state (`game.started`,
`game.current_question`), the current player list, `time_left` (the remaining answer
time when a question is currently being answered, otherwise `null`),
`player_scores` (the totals accumulated so far, without the open question's
contributions - those are added once the results screen is shown) and `answer_count`
(answers on the open question, otherwise `null`), so a returning admin client can
jump straight into the running game - timer and scoreboard included - instead of the
lobby. After a successful (re-)registration the server emits `admin_reconnected` to
the game room, so clients can remove their "host left" hints.

The payloads of both `joined_game` and `rejoined_game` contain the `game_mode`
of the game. Clients should take it from there and not fetch it via a separate
HTTP request keyed on the URL — after a page refresh the game-pin isn't
necessarily in the URL anymore (e.g. when it was typed manually), so such a
request can fail and leave the client with the wrong game mode.
## API-Docs

### Init

Event: `join_game`

body: `{game_id}` (the host's secret from the start-game response; players never get it)

return: `None`

### Get Game Data

Event: `get_game_data`

body: `{game_id}`

return (example):

```json
{
  "quiz_id": "26058ee8-6c6f-41e0-9d3d-70c82e38d9de",
  "questions": [
    {
      "question": "Is ClassQuiz cool?",
      "answers": [
        {
          "right": true,
          "answer": "Yes"
        },
        {
          "right": false,
          "answer": "No"
        }
      ]
    },
    {
      "question": "Do you like open source?",
      "answers": [
        {
          "right": true,
          "answer": "Yes"
        },
        {
          "right": false,
          "answer": "No"
        },
        {
          "right": false,
          "answer": "Maybe"
        }
      ]
    }
  ],
  "game_id": "d2923b0a-f02e-45b7-8876-268b473beb06",
  "game_pin": "45823169",
  "started": false
}
```
