<!--
SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->

<!--suppress ALL -->
<script lang="ts">
	import { socket } from '$lib/socket';
	import JoinGame from '$lib/play/join.svelte';
	import type {
		Answer,
		AnswerReturnData,
		PlayGamePlayer,
		Question as QuestionType,
		SetQuestionNumber
	} from '$lib/quiz_types';
	import ShowTitle from '$lib/play/title.svelte';
	import Question from '$lib/play/question.svelte';
	import { navbarVisible } from '$lib/stores.svelte.ts';
	import ShowEndScreen from '$lib/play/admin/final_results.svelte';
	import KahootResults from '$lib/play/results_kahoot.svelte';
	import { getLocalization } from '$lib/i18n';
	import Cookies from 'js-cookie';
	const { t } = getLocalization();

	interface Props {
		// Exports
		data: any;
	}

	let { data }: Props = $props();
	let { game_pin } = $state(data);

	// Types
	interface GameMeta {
		started: boolean;
	}

	let game_mode = $state();
	let final_results: Array<null> | Array<Array<PlayerAnswer>> = $state([null]);

	interface PlayerAnswer {
		username: string;
		answer: string;
		right: string;
	}

	// Variables init
	let question_index = $state('');
	let unique = $state({});
	navbarVisible.visible = false;
	let answer_results: Array<AnswerReturnData> | undefined = $state();
	let gameData: undefined | PlayGamePlayer = $state();
	let solution: QuestionType | undefined = $state();
	let username = $state('');
	let scores = $state({});
	let gameMeta: GameMeta = $state({
		started: false
	});

	let question: QuestionType | undefined = $state();

	let preventReload = true;

	// Functions
	function restart() {
		unique = {};
	}

	const confirmUnload = (event: Event) => {
		if (preventReload) {
			event.preventDefault();
			// eslint-disable-next-line @typescript-eslint/ban-ts-comment
			// @ts-ignore
			event.returnValue = '';
		}
	};

	socket.on('time_sync', (data) => {
		socket.emit('echo_time_sync', data);
	});

	// Re-set the game-relevant state, so the player can join again with the form below
	const resetToJoinForm = () => {
		gameData = undefined;
		gameMeta.started = false;
		question_index = '';
		question = undefined;
		answer_results = undefined;
	};

	socket.on('connect', async () => {
		console.log('Connected!');
		const cookie_data = Cookies.get('joined_game');
		if (!cookie_data) {
			return;
		}
		const data = JSON.parse(cookie_data);
		if (game_pin && data.game_pin !== game_pin) {
			// Stored session from another game - clean it up
			Cookies.remove('joined_game');
			return;
		}
		if (!data.player_token) {
			// Stored session predates the token-based rejoin - it can't be used anymore
			Cookies.remove('joined_game');
			return;
		}
		socket.emit('rejoin_game', {
			username: data.username,
			game_pin: data.game_pin,
			player_token: data.player_token
		});
		const res = await fetch(`/api/v1/quiz/play/check_captcha/${game_pin}`);
		const json = await res.json();
		game_mode = json.game_mode;
	});

	// Socket-events
	socket.on('joined_game', (data: PlayGamePlayer, player_token: string) => {
		gameData = data;
		// eslint-disable-next-line no-undef
		plausible('Joined Game', { props: { game_id: gameData?.game_id } });
		Cookies.set('joined_game', JSON.stringify({ username, game_pin, player_token }), {
			expires: new Date(Date.now() + 2 * 60 * 60 * 1000) // 2 hours, matching the server-side session
		});
	});
	socket.on('rejoined_game', (data: PlayGamePlayer, player_token: string) => {
		gameData = data;
		if (data.started) {
			gameMeta.started = true;
		}
		// Refresh the cookie with the token again - a stale sid from the old
		// cookie would break every further rejoin after this one
		const cookie_data = Cookies.get('joined_game');
		if (cookie_data) {
			const cookie = JSON.parse(cookie_data);
			Cookies.set('joined_game', JSON.stringify({ ...cookie, player_token }), {
				expires: new Date(Date.now() + 2 * 60 * 60 * 1000)
			});
		}
	});

	// The backend rejected the rejoin (e.g. the game expired or the browser
	// data doesn't belong to this game), so give the join form back to the player
	socket.on('rejoin_failed', () => {
		Cookies.remove('joined_game');
		resetToJoinForm();
	});

	// Late local (re-)joins after the game started are refused by the backend
	socket.on('game_already_started', () => {
		window.alert('The game has already started. You can no longer join!');
	});

	socket.on('game_not_found', () => {
		const cookie_data = Cookies.get('joined_game');
		if (cookie_data) {
			Cookies.remove('joined_game');
			window.location.reload();
			return;
		}
	});

	socket.on('set_question_number', (data: SetQuestionNumber) => {
		solution = undefined;
		restart();
		question = data.question;
		question_index = data.question_index;
		answer_results = undefined;
	});

	socket.on('start_game', () => {
		gameMeta.started = true;
	});

	socket.on('question_results', (data: AnswerReturnData[]) => {
		restart();
		answer_results = data;
	});

	socket.on('username_already_exists', () => {
		window.alert('Username already exists!');
	});

	socket.on('kick', () => {
		window.alert('You got kicked');
		preventReload = false;
		game_pin = '';
		username = '';
		Cookies.remove('joined_game');
		Cookies.set('kicked', 'value', { expires: 1 });
		window.location.reload();
	});
	socket.on('final_results', (data) => {
		final_results = data;
		Cookies.remove('joined_game');
	});

	socket.on('solutions', (data: QuestionType) => {
		solution = data;
	});

	// The backend answers with `error` when something invalid was sent (e.g. a
	// broken game data), at least leave a trace in the console instead of nothing
	socket.on('error', (e) => {
		console.error('classquiz socket error', e);
	});

	let bg_color = $derived(gameData ? gameData.background_color : undefined);

	// The rest
</script>

<svelte:window onbeforeunload={confirmUnload} />
<svelte:head>
	<title>ClassQuiz - Play</title>
</svelte:head>
<div
	class="min-h-screen min-w-full"
	style="background: {bg_color ? bg_color : 'transparent'}"
	class:text-black={bg_color}
>
	<div>
		{#if !gameMeta.started && gameData === undefined}
			<JoinGame bind:game_pin bind:game_mode bind:username />
		{:else if JSON.stringify(final_results) !== JSON.stringify([null])}
			<ShowEndScreen bind:data={scores} show_final_results={true} {username} />
		{:else if gameData !== undefined && question_index === ''}
			<ShowTitle
				title={gameData.title}
				description={gameData.description}
				cover_image={gameData.cover_image}
			/>
		{:else if gameMeta.started && gameData !== undefined && question_index !== '' && answer_results === undefined}
			{#key unique}
				<div class="text-black dark:text-black">
					<Question bind:game_mode bind:question {question_index} {solution} />
				</div>
			{/key}
		{:else if gameMeta.started && answer_results !== undefined}
			{#if answer_results === null}
				<div class="w-full flex justify-center">
					<h1 class="text-3xl">{$t('admin_page.no_answers')}</h1>
				</div>
			{:else}
				<div>
					<h2 class="text-center text-3xl mb-8">{$t('words.result', { count: 2 })}</h2>
				</div>
				{#key unique}
					<KahootResults {username} question_results={answer_results} bind:scores />
				{/key}
			{/if}
		{/if}
	</div>
</div>
