<!--
SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->

<script lang="ts">
	import { socket } from '$lib/socket';
	import { getLocalization } from '$lib/i18n';
	import { navbarVisible } from '$lib/stores.svelte.ts';
	import SomeAdminScreen from '$lib/admin.svelte';
	import GameNotStarted from '$lib/play/admin/game_not_started.svelte';
	import { browser } from '$app/environment';
	import { onMount } from 'svelte';
	import FinalResults from '$lib/play/admin/final_results.svelte';
	import GrayButton from '$lib/components/buttons/gray.svelte';
	import { page } from '$app/state';
	import { replaceState } from '$app/navigation';
	import { SocketGameControls } from '$lib/play/admin/socket_game_controls.ts';
	import type { IGameState } from '$lib/play/admin/game_state.ts';
	import { QuizQuestionType, type PlayGame, type QuizData } from '$lib/quiz_types';
	import type { Player, PlayerAnswer } from '$lib/admin';
	import { tinykeys } from '$lib/tinykeys';
	import { use } from 'marked';

	navbarVisible.visible = false;

	const { t } = getLocalization();

	// let gameData = {
	// 	game_id: 'a7ddb6af-79ab-45e0-b996-6254c1ad9818',
	// 	game_pin: '66190765'

	interface Props {
		// };
		game_pin: string;
		game_token: string;
		auto_connect: boolean;
	}

	class GameState implements IGameState {
		public game_id: string;
		public players: Player[];
		public player_scores: Record<string, number>;
		public selected_question: number;
		public timer_res?: string;
		public question_results: any;
		public answer_count: number;
		public shown_question_now: number;
		public final_results: Array<null> | Array<Array<PlayerAnswer>>;
		public game_started: boolean;
		public quiz_data: PlayGame | null;
		public control_visible: boolean;

		constructor(game_id: string) {
			this.game_id = game_id;
			this.players = $state([]);
			this.player_scores = $state({});
			this.selected_question = $state(-1);
			this.timer_res = $state(undefined);
			this.quiz_data = $state(null);
			this.control_visible = $state(true);
			this.shown_question_now = $state(-1);
			this.final_results = $state([null]);
			this.game_started = $state(false);
			this.question_results = $state(null);
			this.answer_count = $state(0);
		}

		is_game_ready_to_start(): boolean {
			return !this.game_started && this.players.length > 0;
		}

		is_game_starting(): boolean {
			return this.game_started && this.selected_question === -1;
		}

		is_active_question_last_question(): boolean {
			return this.selected_question + 1 === this.quiz_data.questions.length;
		}

		is_question_results_visible(): boolean {
			return this.timer_res === '0' && this.question_results !== null;
		}

		is_active_question_slide(): boolean {
			return (
				this.quiz_data?.questions?.[this.selected_question]?.type === QuizQuestionType.SLIDE
			);
		}

		is_question_ended(): boolean {
			return (
				this.timer_res === '0' &&
				this.question_results === null &&
				this.selected_question !== -1
			);
		}

		is_question_still_ongoing(): boolean {
			return this.timer_res !== '0' && this.selected_question !== -1;
		}
	}

	let { data }: Props = $props();
	let game_mode = $state();
	let { auto_connect, game_token } = $state(data);
	const game_pin = data.game_pin;
	if (browser) {
		const storage_key = `admin_token:${game_pin}`;
		if (game_token !== '') {
			// Old-style link with the host secret in the URL: keep it and clean the address bar
			localStorage.setItem(storage_key, game_token);
		} else {
			// localStorage, so a browser restart or a second tab on this computer can still host the game
			game_token = localStorage.getItem(storage_key) ?? '';
		}
	}
	let errorMessage = $state('');
	let selected_language: string | undefined = $state();
	let available_languages: undefined | string[] = $state();
	let success = $state(false);
	let dataexport_download_a = $state();
	let warnToLeave = true;
	let export_token: string | undefined = $state(undefined);
	let wakelock: undefined | WakeLockSentinel = $state();
	let username_avatar_map: undefined | { [username: string]: string } = $state();

	const socket_game_controls: SocketGameControls = new SocketGameControls(socket);
	let game_state: GameState = $state(new GameState(game_token));

	const connect = async () => {
		if (game_token === '') {
			// eslint-disable-next-line @typescript-eslint/ban-ts-comment
			// @ts-ignore
			errorMessage = $t('admin_page.host_token_missing');
			return;
		}
		socket.emit('register_as_admin', {
			game_pin: game_pin,
			game_id: game_token
		});
		const res = await fetch(`/api/v1/quiz/play/check_captcha/${game_pin}`);
		const json = await res.json();
		game_mode = json.game_mode;
	};
	const remove_token_from_url = () => {
		if (!page.url.searchParams.has('token')) {
			return;
		}
		const clean_url = new URL(page.url);
		clean_url.searchParams.delete('token');
		try {
			replaceState(clean_url, page.state);
		} catch (_) {
			// router not ready yet
			setTimeout(remove_token_from_url, 50);
		}
	};
	onMount(async () => {
		remove_token_from_url();
		try {
			wakelock = await navigator.wakeLock.request();
		} catch (_) {}
		if (auto_connect) {
			connect();
		}
		tinykeys(window, {
			Enter: next_action,
			Space: next_action
		});
	});
	socket.on('session_id', (d) => {
		const session_id = d.session_id;
	});

	socket.on(
		'registered_as_admin',
		(data: {
			game_id: string;
			game: PlayGame;
			players?: Player[];
			time_left?: number | null;
			player_scores?: Record<string, number>;
			answer_count?: number | null;
		}) => {
			game_state.quiz_data = data['game'];
			available_languages = data.game.meta_translations
				? Object.keys(data.game.meta_translations)
				: undefined;
			if (data.game.started) {
				game_state.game_started = true;
				game_state.selected_question = data.game.current_question;
				game_state.shown_question_now = data.game.current_question;
				game_state.timer_res =
					data.time_left !== null && data.time_left !== undefined
						? String(data.time_left)
						: '0';
			}
			if (data.players) {
				game_state.players = data.players;
			}
			if (data.player_scores) {
				game_state.player_scores = data.player_scores;
			}
			if (typeof data.answer_count === 'number') {
				game_state.answer_count = data.answer_count;
			}
			success = true;
		}
	);
	socket.on('player_joined', (int_data: Player) => {
		game_state.players = [...game_state.players, int_data];
	});
	socket.on('player_left', (data: { username: string }) => {
		game_state.players = game_state.players.filter((p) => p.username !== data.username);
	});
	socket.on('already_registered_as_admin', () => {
		// eslint-disable-next-line @typescript-eslint/ban-ts-comment
		// @ts-ignore
		errorMessage = $t('admin_page.already_registered_as_admin');
	});
	socket.on('game_not_found', () => {
		// eslint-disable-next-line @typescript-eslint/ban-ts-comment
		// @ts-ignore
		errorMessage = $t('admin_page.game_not_found');
	});
	socket.on('error', () => {
		if (success) {
			return;
		}
		// eslint-disable-next-line @typescript-eslint/ban-ts-comment
		// @ts-ignore
		errorMessage = $t('admin_page.host_token_missing');
	});

	socket.on('start_game', (_) => {
		game_state.game_started = true;
	});

	socket.on('control_visibility', (data: { visible: boolean }) => {
		game_state.control_visible = data.visible;
	});

	socket.on('export_token', (int_data: string) => {
		warnToLeave = false;
		export_token = int_data;

		setTimeout(() => {
			warnToLeave = true;
		}, 200);
	});

	socket.on('results_saved_successfully', (_) => {
		results_saved = true;
	});

	socket.on('avatar_updated', (data: { [username: string]: string }) => {
		username_avatar_map = { ...username_avatar_map, ...data };
	});

	const confirmUnload = (event) => {
		if (warnToLeave) {
			event.preventDefault();
			// eslint-disable-next-line @typescript-eslint/ban-ts-comment
			// @ts-ignore
			event.returnValue = '';
		}
	};

	const request_answer_export = (e: Event) => {
		e.preventDefault();
		socket.emit('get_export_token');
	};
	const save_quiz = () => {
		socket.emit('save_quiz');
	};

	let darkMode = false;
	if (browser) {
		darkMode =
			localStorage.theme === 'dark' ||
			(!('theme' in localStorage) &&
				window.matchMedia('(prefers-color-scheme: dark)').matches);
	}

	let bg_color = $derived(
		game_state.quiz_data ? game_state.quiz_data.background_color : undefined
	);
	let bg_image = $derived(
		game_state.quiz_data ? game_state.quiz_data.background_image : undefined
	);
	let results_saved = $state(false);

	let show_final_results = $derived(
		JSON.stringify(game_state.final_results) !== JSON.stringify([null])
	);

	// This function in called in every keyboard event in this page
	const next_action = () => {
		if (
			game_state.is_active_question_last_question() &&
			(game_state.is_question_results_visible() || game_state.is_active_question_slide())
		) {
			socket_game_controls.get_final_results();
		} else if (
			game_state.is_game_starting() ||
			game_state.is_question_results_visible() ||
			game_state.is_active_question_slide()
		) {
			socket_game_controls.set_question_number(game_state.selected_question + 1);
		} else if (game_state.is_question_still_ongoing()) {
			socket_game_controls.show_solutions();
			game_state.timer_res = '0';
		} else if (game_state.is_question_ended()) {
			socket_game_controls.get_question_results(game_token, game_state.shown_question_now);
		} else {
			console.warn('No action available for this event');
		}
	};
</script>

<svelte:window onbeforeunload={confirmUnload} />
<svelte:head>
	<title>ClassQuiz - Host</title>
</svelte:head>
<div
	class="min-h-screen min-w-full"
	style="background-repeat: no-repeat;background-size: 100% 100%;background-image: {bg_image
		? `url('${bg_image}')`
		: `unset`}; background-color: {bg_color ? bg_color : 'transparent'}"
	class:text-black={bg_color}
>
	{#if show_final_results}
		{#if game_state.control_visible}
			<div class="w-screen flex justify-center mt-16">
				<div class="w-fit">
					{#if export_token === undefined}
						<GrayButton onclick={request_answer_export}
							>{$t('admin_page.request_export_results')}</GrayButton
						>
					{:else}
						<GrayButton
							target="_blank"
							href="/api/v1/quiz/export_data/{export_token}?ts={new Date().getTime()}&game_pin={game_pin}"
							>{$t('admin_page.download_export_results')}</GrayButton
						>
					{/if}
				</div>
			</div>
			<div class="w-screen flex justify-center mt-2">
				<div class="w-fit">
					<GrayButton onclick={save_quiz} flex={true} disabled={results_saved}>
						{#if results_saved}
							<svg
								class="w-4 h-4"
								aria-hidden="true"
								fill="none"
								stroke="currentColor"
								stroke-width="2"
								viewBox="0 0 24 24"
								xmlns="http://www.w3.org/2000/svg"
							>
								<path
									d="M5 13l4 4L19 7"
									stroke-linecap="round"
									stroke-linejoin="round"
								/>
							</svg>
						{:else}{$t('admin_page.save_results')}{/if}
					</GrayButton>
				</div>
			</div>
		{/if}
		<FinalResults
			bind:data={game_state.player_scores}
			{show_final_results}
			{username_avatar_map}
		/>
	{/if}
	{#if !success}
		{#if errorMessage !== ''}
			<p class="text-red-700">{errorMessage}</p>
		{/if}
	{:else if !game_state.game_started}
		<GameNotStarted
			{username_avatar_map}
			{game_pin}
			bind:game_state
			{socket_game_controls}
			cqc_code={page.url.searchParams.get('cqc_code')}
			bind:selected_language
			{available_languages}
		/>
	{:else}
		<SomeAdminScreen
			{username_avatar_map}
			{game_token}
			{bg_color}
			bind:game_state
			bind:selected_language
			{available_languages}
			{show_final_results}
		/>
	{/if}
</div>
<a
	onclick={request_answer_export}
	href="#"
	target="_blank"
	bind:this={dataexport_download_a}
	download=""
	class="absolute size-px overflow-hidden whitespace-nowrap opacity-0">Download</a
>
