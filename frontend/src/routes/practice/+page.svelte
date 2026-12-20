<!--
SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->
<script lang="ts">
	import { page } from '$app/state';
	import type { PublicQuiz, Question as QuestionType } from '$lib/quiz_types';
	import Spinner from '$lib/Spinner.svelte';
	import TitleScreen from '$lib/practice/title_screen.svelte';
	import Question from '$lib/practice/question.svelte';
	import { is_id } from '$lib/ids';

	let quiz: PublicQuiz | undefined = $state();
	let unique = $state({});

	let selected_question = $state(-1);

	let selected_language: string | undefined = $state();

	const get_quiz = async (): Promise<PublicQuiz> => {
		const quiz_id = page.url.searchParams.get('quiz_id');
		if (!is_id(quiz_id)) {
			throw 404;
		}
		const res = await fetch(`/api/v1/quiz/get/public/${quiz_id}`);
		if (!res.ok) {
			throw res.status;
		}
		quiz = await res.json();
		return quiz as PublicQuiz;
	};
	const reload_q = () => {
		unique = {};
	};
</script>

{#await get_quiz()}
	<Spinner />
{:then q}
	{@const available_languages = q.meta_translations
		? Object.keys(q.meta_translations)
		: q.meta_translations}
	<div class="h-full overflow-hidden">
		{#if selected_question === -1}
			<TitleScreen data={q} />
		{:else}
			{#key unique}
				{@const translations = (() => {
					if (!q.translations) {return undefined}
					const questionTranslations: { [lng: string]: QuestionType } = {};
					for (const lng in q.translations) {
						questionTranslations[lng] = q.translations[lng][selected_question];
					}
					return questionTranslations
				})()}
				<Question
					question={q.questions[selected_question]}
					{selected_language}
					{translations}
				/>
			{/key}
		{/if}

		<div class="grid grid-cols-3 h-fit px-20 mt-6 absolute bottom-0 w-full">
			<button
				title="Show previous question"
				class="flex justify-start transition-all disabled:opacity-60"
				disabled={selected_question <= -1}
				onclick={() => {
					selected_question -= 1;
				}}
			>
				<svg
					class="w-16 h-16"
					fill="none"
					stroke="currentColor"
					viewBox="0 0 24 24"
					xmlns="http://www.w3.org/2000/svg"
				>
					<path
						stroke-linecap="round"
						stroke-linejoin="round"
						stroke-width="2"
						d="M15 19l-7-7 7-7"
					/>
				</svg>
			</button>
			<div>
				{#if q.default_language && available_languages}
					<div class="mx-auto flex p-2">
						<select
							bind:value={selected_language}
							class="h-full w-fit p-2 bg-gray-50 dark:bg-gray-700 rounded-lg mx-auto"
						>
							<option value={q.default_language}>{q.default_language}</option>
							{#each available_languages as lng}
								<option value={lng}>{lng}</option>
							{/each}
						</select>
					</div>
				{/if}
			</div>
			<button
				title="Show next question"
				class="flex justify-end transition-all disabled:opacity-60"
				disabled={selected_question >= q.questions.length - 1}
				onclick={() => {
					reload_q();
					selected_question += 1;
				}}
			>
				<svg
					class="w-16 h-16"
					fill="none"
					stroke="currentColor"
					viewBox="0 0 24 24"
					xmlns="http://www.w3.org/2000/svg"
				>
					<path
						stroke-linecap="round"
						stroke-linejoin="round"
						stroke-width="2"
						d="M9 5l7 7-7 7"
					/>
				</svg>
			</button>
		</div>
	</div>
{:catch e}
	{#if e === 404 || e === 400}
		<h1 class="text-center text-5xl">Quiz not found!</h1>
	{:else}
		<h1 class="text-center text-5xl">unknown error!</h1>
	{/if}
{/await}
