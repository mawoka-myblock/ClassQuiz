<!--
SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->

<script lang="ts">
	import { captcha_enabled } from '$lib/config';
	import StartGameBackground from './start_game_background.svg';
	import { fade } from 'svelte/transition';
	import Spinner from '$lib/Spinner.svelte';
	import { onMount } from 'svelte';
	import { createTippy } from 'svelte-tippy';
	import { getLocalization } from '$lib/i18n';

	const { t } = getLocalization();
	let { quiz_id = $bindable() } = $props();
	let captcha_selected = $state(false);
	let selected_game_mode = $state('kahoot');
	let loading = $state(false);
	let custom_field = $state('');
	let cqcs_enabled = $state(false);
	let randomized_answers = $state(false);
	let allow_avatars = $state(true);

	const tippy = createTippy({
		arrow: true,
		animation: 'perspective-subtle',
		placement: 'top-start',
		allowHTML: true
	});

	onMount(() => {
		const ls_data = localStorage.getItem('custom_field');
		custom_field = ls_data ? ls_data : '';
	});

	const start_game = async (id: string) => {
		let res;
		loading = true;
		localStorage.setItem('custom_field', custom_field);
		const cqcs_enabled_parsed = cqcs_enabled ? 'True' : 'False';
		const randomized_answers_parsed = randomized_answers ? 'True' : 'False';
		if (captcha_enabled && captcha_selected) {
			res = await fetch(
				`/api/v1/quiz/start/${id}?captcha_enabled=True&game_mode=${selected_game_mode}&custom_field=${custom_field}&cqcs_enabled=${cqcs_enabled_parsed}&allow_avatars=${allow_avatars}`,
				{
					method: 'POST'
				}
			);
		} else {
			res = await fetch(
				`/api/v1/quiz/start/${id}?captcha_enabled=False&game_mode=${selected_game_mode}&custom_field=${custom_field}&cqcs_enabled=${cqcs_enabled_parsed}&randomize_answers=${randomized_answers_parsed}&allow_avatars=${allow_avatars}`,
				{
					method: 'POST'
				}
			);
		}
		if (res.status !== 200) {
			/*			alertModal.set({
				open: true,
				title: 'Start failed',
				body: `Failed to start game, ${await res.text()}`
			});*/
			/*alertModal.subscribe((_) => {
				window.location.assign('/account/login?returnTo=/dashboard');
			});*/
			alert('Starting game failed');
			window.location.assign('/account/login?returnTo=/dashboard');
		} else {
			const data = await res.json();
			// eslint-disable-next-line no-undef
			plausible('Started Game', { props: { quiz_id: id } });
			// The game id is the host secret, so it stays out of the address bar and history
			localStorage.setItem(`admin_token:${data.game_pin}`, data.game_id);
			window.location.assign(
				`/admin?pin=${data.game_pin}&connect=1&cqc_code=${data.cqc_code}`
			);
		}
	};

	const on_parent_click = (e: Event) => {
		if (e.target !== e.currentTarget) {
			return;
		}
		quiz_id = null;
	};
	const close_start_game_if_esc_is_pressed = (key: KeyboardEvent) => {
		if (key.code === 'Escape') {
			quiz_id = null;
		}
	};
	onMount(() => {
		document.body.addEventListener('keydown', close_start_game_if_esc_is_pressed);
	});
</script>

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
<div
	class="fixed top-0 left-0 flex justify-center w-screen h-screen bg-black/60 z-50 text-black"
	transition:fade|global={{ duration: 100 }}
	onclick={on_parent_click}
	role="alert"
>
	<div
		class="w-5/6 h-5/6 bg-black m-auto rounded-lg shadow-lg p-4 flex flex-col"
		style="background-image: url({StartGameBackground}); background-color: #DFDBE5;"
	>
		<div class="flex justify-center w-full">
			<label
				for="large-toggle"
				class="inline-flex relative items-center cursor-pointer"
				class:pointer-events-none={!captcha_enabled}
				class:opacity-50={!captcha_enabled}
			>
				<input
					type="checkbox"
					bind:checked={captcha_selected}
					id="large-toggle"
					class="sr-only peer"
				/>
				<span
					class="w-14 h-7 bg-gray-200 rounded-full
					peer-focus:outline-hidden peer-focus:ring-4 peer-focus:ring-blue-300
					dark:peer-focus:ring-blue-800 dark:bg-gray-700
					peer-checked:bg-blue-600
					relative
					after:content-['']
					after:absolute after:top-0.5 after:start-[4px]
					after:bg-white after:border-gray-300 after:border
					after:rounded-full after:h-6 after:w-6
					after:transition-all
					peer-checked:after:translate-x-full
					rtl:peer-checked:after:-translate-x-full"
				></span>
				<span class="ms-3 text-sm font-medium text-gray-900"
					>{captcha_selected
						? $t('start_game.captcha_enabled')
						: $t('start_game.captcha_disabled')}</span
				>
			</label>
		</div>
		{#if captcha_selected}
			<div class="flex justify-center mt-2" in:fade|global>
				<p class="w-1/3">
					{$t('start_game.captcha_message')}
				</p>
			</div>
		{/if}

		<div class="grid grid-cols-2 gap-8 my-auto">
			<button
				class="rounded-lg bg-white shadow-lg cursor-pointer transition-all p-2"
				class:opacity-50={selected_game_mode !== 'kahoot'}
				onclick={() => {
					selected_game_mode = 'kahoot';
				}}
			>
				<h2 class="text-center text-2xl">{$t('words.normal')}</h2>
				<p>
					{$t('start_game.normal_mode_description')}
				</p>
			</button>
			<button
				class="rounded-lg bg-white shadow-lg cursor-pointer transition-all p-2"
				class:opacity-50={selected_game_mode !== 'normal'}
				onclick={() => {
					selected_game_mode = 'normal';
				}}
			>
				<h2 class="text-center text-2xl">{$t('start_game.old_school_mode')}</h2>
				<p>
					{$t('start_game.old_school_mode_description')}
				</p>
			</button>
		</div>
		<div class="flex justify-center items-center my-auto">
			<label class="mr-4">{$t('result_page.custom_field')}</label>
			<input
				bind:value={custom_field}
				class="rounded-lg p-2 outline-hidden placeholder:italic"
				placeholder="Phone Number or Email"
			/>
		</div>
		<div class="flex justify-center w-full my-auto">
			<label for="cqc-toggle" class="inline-flex relative items-center cursor-pointer">
				<input
					type="checkbox"
					bind:checked={cqcs_enabled}
					id="cqc-toggle"
					class="sr-only peer"
				/>
				<span
					class="w-14 h-7 bg-gray-200 rounded-full
					peer-focus:outline-hidden peer-focus:ring-4 peer-focus:ring-blue-300
					dark:peer-focus:ring-blue-800 dark:bg-gray-700
					peer-checked:bg-blue-600
					relative
					after:content-['']
					after:absolute after:top-0.5 after:start-[4px]
					after:bg-white after:border-gray-300 after:border
					after:rounded-full after:h-6 after:w-6
					after:transition-all
					peer-checked:after:translate-x-full
					rtl:peer-checked:after:-translate-x-full"
				></span>
				<span class="ms-3 text-sm font-medium text-gray-900 inline-flex items-center gap-1">
					{$t(cqcs_enabled ? 'start_game.cqc_enabled' : 'start_game.cqc_disabled')}
					<a
						href="/controller"
						target="_blank"
						use:tippy={{ content: $t('start_game.cqc_description') }}
						aria-label={$t('start_game.cqc_description')}
						class="cursor-help inline-flex"
					>
						<!-- heroicons/information-circle -->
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
								stroke-linecap="round"
								stroke-linejoin="round"
								d="m11.25 11.25.041-.02a.75.75 0 0 1 1.063.852l-.708 2.836a.75.75 0 0 0 1.063.853l.041-.021M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Zm-9-3.75h.008v.008H12V8.25Z"
							/>
						</svg>
					</a>
				</span>
			</label>
		</div>
		<div class="flex justify-center w-full my-auto">
			<label
				for="randomized-answers-toggle"
				class="inline-flex relative items-center cursor-pointer"
			>
				<input
					type="checkbox"
					bind:checked={randomized_answers}
					id="randomized-answers-toggle"
					class="sr-only peer"
				/>
				<span
					class="w-14 h-7 bg-gray-200 rounded-full
					peer-focus:outline-hidden peer-focus:ring-4 peer-focus:ring-blue-300
					dark:peer-focus:ring-blue-800 dark:bg-gray-700
					peer-checked:bg-blue-600
					relative
					after:content-['']
					after:absolute after:top-0.5 after:start-[4px]
					after:bg-white after:border-gray-300 after:border
					after:rounded-full after:h-6 after:w-6
					after:transition-all
					peer-checked:after:translate-x-full
					rtl:peer-checked:after:-translate-x-full"
				></span>
				<span class="ms-3 text-sm font-medium text-gray-900"
					>{$t('start_game.randomize_answers')}</span
				>
			</label>
		</div>
		<div class="flex justify-center w-full my-auto">
			<label for="allow-avatars" class="inline-flex relative items-center cursor-pointer">
				<input
					type="checkbox"
					bind:checked={allow_avatars}
					id="allow-avatars"
					class="sr-only peer"
				/>
				<span
					class="w-14 h-7 bg-gray-200 rounded-full
					peer-focus:outline-hidden peer-focus:ring-4 peer-focus:ring-blue-300
					dark:peer-focus:ring-blue-800 dark:bg-gray-700
					peer-checked:bg-blue-600
					relative
					after:content-['']
					after:absolute after:top-0.5 after:start-[4px]
					after:bg-white after:border-gray-300 after:border
					after:rounded-full after:h-6 after:w-6
					after:transition-all
					peer-checked:after:translate-x-full
					rtl:peer-checked:after:-translate-x-full"
				></span>
				<span class="ms-3 text-sm font-medium text-gray-900"
					>{$t('start_game.allow_avatars')}</span
				>
			</label>
		</div>

		<button
			class="mt-auto mx-auto bg-green-500 p-4 rounded-lg shadow-lg hover:bg-green-400 transition-all marck-script text-2xl"
			onclick={() => {
				start_game(quiz_id);
			}}
		>
			{#if loading}
				<Spinner my_20={false} />
			{:else}
				{$t('start_game.start_game')}
			{/if}
		</button>
	</div>
</div>
