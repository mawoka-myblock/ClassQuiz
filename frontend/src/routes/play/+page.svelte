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
		ReturnQuestion,
		SetQuestionNumber
	} from '$lib/quiz_types';
	import ShowWaiting from '$lib/play/waiting.svelte';
	import Question from '$lib/play/question.svelte';
	import { navbarVisible } from '$lib/stores.svelte.ts';
	import ShowEndScreen from '$lib/play/admin/final_results.svelte';
	import KahootResults from '$lib/play/results_kahoot.svelte';
	import GrayButton from '$lib/components/buttons/gray.svelte';
	import { getLocalization } from '$lib/i18n';
	import Cookies from 'js-cookie';
	import { onMount } from 'svelte';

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
	let available_languages: undefined | string[] = $state();
	let selected_language: undefined | string = $state();
	let default_language: undefined | string = $state();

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

	let question: ReturnQuestion | undefined = $state();

	let question_translation: { [lng: string]: ReturnQuestion } | undefined = $state();

	let wakelock: undefined | WakeLockSentinel = $state();

	let avatar: string | undefined = $state();

	let preventReload = true;

	// Functions
	function restart() {
		unique = {};
	}

	onMount(async () => {
		try {
			wakelock = await navigator.wakeLock.request();
		} catch (_) {}
	});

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
		host_available = true;
		confirming_leave = false;
		scored_through = -1;
	};

	let scored_through = $state(-1);
	const accumulate_scores = (data: AnswerReturnData[], question_index?: number) => {
		if (typeof question_index !== 'number' || question_index <= scored_through) {
			return;
		}
		for (const result of data) {
			scores[result.username] = (scores[result.username] ?? 0) + (result.score ?? 0);
		}
		scored_through = question_index;
	};

	socket.on('connect', () => {
		console.log('Connected!');
		const cookie_data = Cookies.get('joined_game');
		if (!cookie_data) {
			return;
		}
		const data = JSON.parse(cookie_data);
		if (game_pin && data.game_pin !== game_pin) {
			Cookies.remove('joined_game');
			return;
		}
		if (!data.player_token) {
			Cookies.remove('joined_game');
			return;
		}
		username = data.username;
		socket.emit('rejoin_game', {
			username: data.username,
			game_pin: data.game_pin,
			player_token: data.player_token
		});
	});

	// Socket-events
	socket.on('joined_game', (data: PlayGamePlayer, player_token: string) => {
		gameData = data;
		if (data.game_mode) {
			game_mode = data.game_mode;
		}
		if (data.meta_translations) {
			available_languages = Object.keys(data.meta_translations);
			default_language = data.default_language;
			selected_language = data.default_language;
		}
		// eslint-disable-next-line no-undef
		plausible('Joined Game', { props: { game_id: gameData?.game_id } });
		Cookies.set('joined_game', JSON.stringify({ username, game_pin, player_token }), {
			expires: new Date(Date.now() + 2 * 60 * 60 * 1000)
		});
	});
	socket.on('rejoined_game', (data: PlayGamePlayer, player_token: string) => {
		gameData = data;
		if (data.game_mode) {
			game_mode = data.game_mode;
		}
		if (data.meta_translations) {
			available_languages = Object.keys(data.meta_translations);
			default_language = data.default_language;
			selected_language = data.default_language;
		}
		if (data.started) {
			gameMeta.started = true;
		}
		const cookie_data = Cookies.get('joined_game');
		if (cookie_data) {
			const cookie = JSON.parse(cookie_data);
			Cookies.set('joined_game', JSON.stringify({ ...cookie, player_token }), {
				expires: new Date(Date.now() + 2 * 60 * 60 * 1000)
			});
		}
	});

	socket.on('avatar_updated', (data: { [username: string]: string }) => {
		console.log('av update', data);
		if (username in data) {
			avatar = data[username];
		}
	});

	socket.on('rejoin_failed', () => {
		Cookies.remove('joined_game');
		resetToJoinForm();
	});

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
		question_translation = data.question_translations;
		question_index = data.question_index;
		time_left = data.time_left;
		answer_results = undefined;
	});

	socket.on('start_game', () => {
		gameMeta.started = true;
	});

	socket.on('question_results', (data: AnswerReturnData[], question_index?: number) => {
		restart();
		accumulate_scores(data, question_index);
		answer_results = data;
	});

	socket.on('score_sync', (data: AnswerReturnData[], question_index?: number) => {
		if (!Array.isArray(data)) {
			return;
		}
		accumulate_scores(data, question_index);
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
		// rebuild data from server state
		const rebuilt: Record<string, number> = {};
		for (const answers of Object.values(data)) {
			for (const answer of answers as AnswerReturnData[]) {
				rebuilt[answer.username] = (rebuilt[answer.username] ?? 0) + (answer.score ?? 0);
			}
		}
		scores = rebuilt;
		Cookies.remove('joined_game');
		wakelock?.release();
	});

	socket.on('solutions', (data: QuestionType) => {
		solution = data;
	});

	socket.on('error', (e) => {
		console.error('classquiz socket error', e);
	});

	let host_available = $state(true);
	let confirming_leave = $state(false);

	socket.on('admin_disconnected', () => {
		host_available = false;
	});
	socket.on('admin_reconnected', () => {
		host_available = true;
		confirming_leave = false;
	});

	let time_left = $state<number | undefined>();

	// Leave the game voluntarily and get back to the join form
	const leave_game = () => {
		socket.emit('leave_game');
		Cookies.remove('joined_game');
		resetToJoinForm();
	};

	const finish_avatar_edit = () => {
		socket.emit('set_avatar', { avatar });
	};

	let bg_color = $derived(gameData ? gameData.background_color : undefined);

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
			<ShowEndScreen
				bind:data={scores}
				show_final_results={true}
				{username}
				username_avatar_map={undefined}
			/>
		{:else if gameData !== undefined && question_index === ''}
			<ShowWaiting
				title={selected_language
					? (gameData.meta_translations[selected_language]?.title ?? gameData.title)
					: gameData.title}
				description={selected_language
					? (gameData.meta_translations[selected_language]?.description ??
						gameData.description)
					: gameData.description}
				cover_image={gameData.cover_image}
				bind:avatar
				update_avatar={finish_avatar_edit}
				avatar_enabled={gameData.allow_avatars}
			/>
		{:else if gameMeta.started && gameData !== undefined && question_index !== '' && answer_results === undefined}
			{#key unique}
				<div class="text-black dark:text-black">
					<Question
						bind:game_mode
						bind:question
						{question_index}
						{time_left}
						{solution}
						{selected_language}
						translations={question_translation}
					/>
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
					<KahootResults {username} question_results={answer_results} {scores} />
				{/key}
			{/if}
		{/if}
	</div>
	{#if gameData !== undefined && !host_available && JSON.stringify(final_results) === JSON.stringify( [null] )}
		<div class="fixed bottom-0 left-0 right-0 z-50 bg-black/80 text-white p-3">
			<p class="text-center mb-2">{$t('play_page.host_left')}</p>
			{#if !confirming_leave}
				<div class="flex justify-center">
					<GrayButton onclick={() => (confirming_leave = true)}
						>{$t('words.leave_game')}</GrayButton
					>
				</div>
			{:else}
				<div class="flex justify-center items-center gap-3">
					<span>{$t('play_page.leave_confirm')}</span>
					<GrayButton onclick={leave_game}>{$t('words.leave_game')}</GrayButton>
					<GrayButton onclick={() => (confirming_leave = false)}
						>{$t('words.stay')}</GrayButton
					>
				</div>
			{/if}
		</div>
	{/if}
</div>
{#if available_languages && gameData !== undefined && JSON.stringify(final_results) === JSON.stringify( [null] )}
	<div class="fixed bottom-5 left-1/2 bg-gray-50 dark:bg-gray-700 rounded-lg">
		<select bind:value={selected_language} class="h-full w-full p-2">
			<option value={default_language}>{default_language}</option>
			{#each available_languages as lng}
				<option value={lng}>{lng}</option>
			{/each}
		</select>
	</div>
{/if}
