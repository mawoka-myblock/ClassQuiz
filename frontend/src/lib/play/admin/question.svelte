<!--
SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->

<script lang="ts">
	import { QuizQuestionType } from '$lib/quiz_types';
	import type { PlayGame } from '$lib/quiz_types';
	import { get_foreground_color } from '$lib/helpers.js';
	import { kahoot_icons } from '$lib/play/kahoot_mode_assets/kahoot_icons.js';
	import CircularTimer from '$lib/play/circular_progress.svelte';
	import MediaComponent from '$lib/editor/MediaComponent.svelte';
	import { getLocalization } from '$lib/i18n';

	interface Props {
		quiz_data: PlayGame;
		selected_question: number;
		timer_res: string;
		answer_count: number;
		default_colors: string[];
		selected_language?: string;
	}

	let {
		quiz_data,
		selected_question,
		timer_res = $bindable(),
		answer_count,
		default_colors,
		selected_language
	}: Props = $props();

	const { t } = getLocalization();

	let circular_progress = $derived.by(() => {
		try {
			return (
				1 -
				((100 / parseInt(quiz_data.questions[selected_question].time)) *
					parseInt(timer_res)) /
					100
			);
		} catch {
			return 0;
		}
	});
</script>

<div class="flex flex-col justify-center w-screen h-1/6">
	<h1 class="text-6xl text-center">
		{@html quiz_data.translations?.[selected_language ?? 'unknown']?.[selected_question]
			.question ?? quiz_data.questions[selected_question].question}
	</h1>
	<div class="grid grid-cols-3 my-2 relative">
		<span></span>
		<div class="m-auto">
			<CircularTimer text={timer_res} progress={circular_progress} color="#ef4444" />
		</div>
		<p class="m-auto text-3xl">
			{$t('admin_page.answers_submitted', { answer_count: answer_count })}
		</p>
		{#if quiz_data.questions[selected_question].score_multiplier !== 1 && quiz_data.questions[selected_question].score_multiplier}
			<div
				class="flex rounded-full absolute right-8 top-2 bg-yellow-400 text-black text-4xl font-bold opacity-80 w-24 h-24 border-2 border-black"
			>
				<span class="m-auto"
					>x{quiz_data.questions[selected_question].score_multiplier}</span
				>
			</div>
		{/if}
	</div>
</div>
{#if quiz_data.questions[selected_question].image}
	<div class="flex w-full">
		<MediaComponent
			src={quiz_data.questions[selected_question].image}
			muted={false}
			css_classes="max-h-[20vh] object-cover mx-auto mb-8 w-auto"
		/>
	</div>
{/if}
{#if quiz_data.questions[selected_question].type === QuizQuestionType.ABCD || quiz_data.questions[selected_question].type === QuizQuestionType.VOTING || quiz_data.questions[selected_question].type === QuizQuestionType.CHECK}
	<div class="grid grid-rows-2 grid-flow-col auto-cols-auto gap-2 w-full p-4">
		{#each quiz_data.questions[selected_question].answers as answer, i}
			<div
				class="rounded-lg h-fit flex border-2 border-black"
				style="background-color: {answer.color ?? default_colors[i]};"
				class:opacity-50={'right' in answer &&
					!answer.right &&
					timer_res === '0' &&
					quiz_data.questions[selected_question].type === QuizQuestionType.ABCD}
			>
				<img
					class="w-14 inline-block pl-4"
					alt="icon"
					style="color: {get_foreground_color(answer.color ?? default_colors[i])}"
					src={kahoot_icons[i]}
				/>
				<span
					class="text-center text-2xl px-2 py-4 w-full"
					style="color: {get_foreground_color(answer.color ?? default_colors[i])}"
					>{quiz_data.translations?.[selected_language ?? 'unknown']?.[selected_question]
						.answers[i].answer ?? answer.answer}</span
				>
				<span class="pl-4 w-10"></span>
			</div>
		{/each}
	</div>
{:else if quiz_data.questions[selected_question].type === QuizQuestionType.TEXT}
	{#if timer_res === '0'}
		<div class="grid grid-cols-2 gap-2 w-full p-4">
			{#each quiz_data.questions[selected_question].answers as answer, i}
				<div class="rounded-lg h-fit flex bg-[#B07156]">
					<span class="text-center text-2xl px-2 py-4 w-full text-black"
						>{answer.answer}</span
					>
					<span class="pl-4 w-10"></span>
				</div>
			{/each}
		</div>
	{:else}
		<div class="flex justify-center">
			<p class="text-2xl">{$t('admin_page.enter_answer_into_field')}</p>
		</div>
	{/if}
{/if}
