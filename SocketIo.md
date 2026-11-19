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
4. The admin can now set the index of the question which sould be show on the player-screen with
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
   - `set_question_number` when a question is currently being answered
   - `question_results` when the results of the last question (or final results are about to be) shown
   - `final_results` when the game is already over

Note: joining with `join_game` after the game has started is refused with
`game_already_started`, only rejoins with a valid token work afterwards.
## API-Docs

### Init

Event: `join_game`

body: `{game_id}` (obtained by `/api/v1/quiz/join`)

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
