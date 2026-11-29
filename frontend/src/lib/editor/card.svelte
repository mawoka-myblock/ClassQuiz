<!--
SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->

<script lang="ts">
	import { run } from 'svelte/legacy';

	import type { EditorData, Question } from '$lib/quiz_types';
	import { QuizQuestionType } from '$lib/quiz_types';
	import RangeEditor from '$lib/editor/RangeSelectorEditorPart.svelte';
	import { reach } from 'yup';
	import { dataSchema } from '$lib/yupSchemas';
	import Spinner from '../Spinner.svelte';
	import { createTippy } from 'svelte-tippy';
	import { getLocalization } from '$lib/i18n';
	import MediaComponent from '$lib/editor/MediaComponent.svelte';
	import { fade } from 'svelte/transition';
	import BrownButton from '$lib/components/buttons/brown.svelte';
	import { question_needs_translation } from '$lib/editor/translations';
	import { get_quiz_language } from '$lib/editor/quiz-languages';
	// import MediaComponent from "$lib/editor/MediaComponent.svelte";

	const { t } = getLocalization();

	const tippy = createTippy({
		arrow: true,
		animation: 'perspective-subtle',
		placement: 'top'
	});

	interface Props {
		data: EditorData;
		selected_question: number;
		edit_id: string;
		editing_language: string;
		base_questions: Question[];
	}

	let {
		data = $bindable(),
		selected_question = $bindable(),
		edit_id = $bindable(),
		editing_language = $bindable(),
		base_questions
	}: Props = $props();

	let advanced_options_open = $state(false);

	let uppyOpen = $state(false);
	let unique = $state({});

	const editing_variant = $derived(
		editing_language !== '' &&
			editing_language !== data.default_language &&
			data.translations != null
			? data.translations[editing_language]
			: undefined
	);
	const untranslated_current = $derived.by(() => {
		// Question-level and selection-independent: the question needs work as
		// long as ANY non-default language variant is still untranslated - even
		// when a complete language is selected in the dropdown.
		return question_needs_translation(
			base_questions,
			data.translations,
			data.default_language,
			selected_question
		);
	});

	/*eslint no-unused-vars: ["error", { "argsIgnorePattern": "^_" }]*/
	const correctTimeInput = (_) => {
		// Parameters like the time are per-question, not per-language: they
		// always edit the base question and are synced into every variant.
		const question = base_questions[selected_question];
		if (question === undefined) {
			return; // e.g. right after a question was added, before the variants are synced
		}
		let time = question.time;
		if (time === null || time === undefined) {
			question.time = '';
			time = '';
		}
		// Older Kahoot imports stored times like "20.0"; truncating those below would give "20."
		if (typeof time === 'string' && time.includes('.') && Number.isFinite(Number(time))) {
			question.time = String(Math.round(Number(time)));
		}
		if (question.time > 3) {
			question.time = question.time.toString().slice(0, 3);
		}
	};
	const set_unique = () => {
		unique = {};
	};
	run(() => {
		correctTimeInput(base_questions[selected_question]?.time);
	});
	run(() => {
		selected_question;
		set_unique();
	});
	let image_url = $state('');

	const update_image_url = () => {
		// The image is a per-question parameter, so it lives on the base question
		image_url = base_questions[selected_question]?.image;
	};
	run(() => {
		update_image_url();
		selected_question;
		base_questions;
	});

	// A data-wrapper for the uploader: question images are per-question
	// parameters and must be written to the base question in every language
	let base_data: EditorData = $state(data);
	$effect.pre(() => {
		base_data = { ...data, questions: base_questions };
	});

	const type_to_name = {
		RANGE: $t('words.range'),
		ABCD: $t('words.multiple_choice'),
		VOTING: $t('words.voting'),
		TEXT: $t('words.text'),
		ORDER: $t('words.order'),
		CHECK: $t('words.check_choice')
	};

	/*
    if (typeof data.questions[selected_question].type !== QuizQuestionType) {
        console.log(data.questions[selected_question].type !== QuizQuestionType.ABCD || data.questions[selected_question].type !== QuizQuestionType.RANGE)
        data.questions[selected_question].type = QuizQuestionType.ABCD;
    }
     */
</script>

<div class="w-full max-h-full pb-10 px-10 h-full">
	<div class="rounded-lg bg-white w-full h-full border-gray-500 dark:bg-gray-700 shadow-2xl">
		<div
			class="h-12 bg-gray-300 rounded-t-lg dark:bg-gray-500 w-full grid grid-cols-3 grid-rows-1"
		>
			<div class="flex p-4 gap-3">
				<span
					class="inline-block bg-gray-600 w-4 h-4 rounded-full hover:bg-red-400 transition"
				></span>
				<span
					class="inline-block bg-gray-600 w-4 h-4 rounded-full hover:bg-yellow-400 transition"
				></span>
				<span
					class="inline-block bg-gray-600 w-4 h-4 rounded-full hover:bg-green-400 transition"
				></span>
			</div>
			<div class="flex w-full">
				{#if data.translations != null && Object.keys(data.translations).length > 0}
					<select
						use:tippy={{ content: $t('editor.not_translated') }}
						bind:value={editing_language}
						class="p-1 rounded-lg border border-gray-500 dark:text-white outline-hidden w-full text-center text-lg h-5/6 my-auto"
						class:bg-red-600={untranslated_current}
						class:dark:bg-red-600={untranslated_current}
						class:bg-white={!untranslated_current}
						class:dark:bg-gray-600={!untranslated_current}
						aria-label={$t('editor.edit_language')}
					>
						<option value={data.default_language}>
							{get_quiz_language(data.default_language)?.name ??
								data.default_language}
							({$t('editor.default_language_short')})
						</option>
						{#each Object.keys(data.translations) as language_code}
							<option value={language_code}
								>{get_quiz_language(language_code)?.name ?? language_code}</option
							>
						{/each}
					</select>
				{/if}
			</div>
			<div class="flex">
				<button
					title="Extra settings"
					class="ml-auto mr-2"
					type="button"
					use:tippy={{ content: $t('editor.advanced_settings') }}
					onclick={() => (advanced_options_open = true)}
				>
					<svg
						class="text-white w-5 h-5"
						aria-hidden="true"
						fill="none"
						stroke="white"
						stroke-width="2"
						viewBox="0 0 24 24"
						xmlns="http://www.w3.org/2000/svg"
					>
						<path
							d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z"
							stroke-linecap="round"
							stroke-linejoin="round"
						/>
						<path
							d="M15 12a3 3 0 11-6 0 3 3 0 016 0z"
							stroke-linecap="round"
							stroke-linejoin="round"
						/>
					</svg>
				</button>
			</div>
		</div>
		{#if data.questions[selected_question] === undefined}
			<!-- Brief fallback while the language variants are being synced
				(e.g. right after a question was added) -->
			<Spinner my_20={false} />
		{:else if data.questions[selected_question].type === QuizQuestionType.SLIDE}
			{#await import('./slide.svelte')}
				<Spinner my_20={false} />
			{:then c}
				<c.default bind:data={base_questions[selected_question]} />
			{/await}
		{:else}
			{@const type = data.questions[selected_question].type}
			<div class="flex flex-col">
				<div class="flex justify-center pt-10 w-full">
					{#key unique}
						{#await import('$lib/inline-editor.svelte')}
							<Spinner my_20={false} />
						{:then c}
							<div
								class="rounded-lg placeholder:italic placeholder:font-normal dark:bg-gray-500"
								class:bg-yellow-500={!reach(
									dataSchema,
									'questions[].question'
								).isValidSync(data.questions[selected_question].question)}
							>
								<c.default bind:text={data.questions[selected_question].question} />
							</div>
						{/await}
					{/key}
				</div>
				{#if base_questions[selected_question].image}
					<div class="flex justify-center pt-10 w-full h-72">
						<div class="h-72 relative">
							<button
								title="Open media uploader"
								class="rounded-full absolute -top-2 -right-2 opacity-70 hover:opacity-100 transition"
								type="button"
								onclick={() => {
									base_questions[selected_question].image = null;
								}}
							>
								<svg
									class="w-6 h-6 bg-red-500 rounded-full"
									fill="none"
									stroke="currentColor"
									viewBox="0 0 24 24"
									xmlns="http://www.w3.org/2000/svg"
								>
									<path
										stroke-linecap="round"
										stroke-linejoin="round"
										stroke-width="2"
										d="M10 14l2-2m0 0l2-2m-2 2l-2-2m2 2l2 2m7-2a9 9 0 11-18 0 9 9 0 0118 0z"
									/>
								</svg>
							</button>
							<MediaComponent bind:src={image_url} />
						</div>
					</div>
				{:else}
					{#await import('$lib/editor/uploader.svelte')}
						<Spinner my_20={false} />
					{:then c}
						<c.default
							bind:modalOpen={uppyOpen}
							bind:edit_id
							bind:data={base_data}
							bind:selected_question
							video_upload={true}
						/>
					{/await}
				{/if}
				<div class="flex flex-row w-2/3 mx-auto">
					<div class="flex justify-center pt-10 w-full">
						<div>
							<svg
								class="w-8 h-8 inline-block"
								fill="none"
								stroke="currentColor"
								viewBox="0 0 24 24"
								xmlns="http://www.w3.org/2000/svg"
							>
								<path
									stroke-linecap="round"
									stroke-linejoin="round"
									stroke-width="2"
									d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"
								/>
							</svg>
							<input
								type="number"
								max="999"
								min="1"
								class="w-20 bg-transparent rounded-lg text-lg border-2 border-gray-500 p-1 outline-hidden focus:shadow-2xl"
								bind:value={base_questions[selected_question].time}
							/>
							<p class="inline-block">s</p>
						</div>
					</div>
					{#if [QuizQuestionType.ABCD, QuizQuestionType.RANGE, QuizQuestionType.TEXT, QuizQuestionType.ORDER, QuizQuestionType.CHECK].includes(data.questions[selected_question].type ?? QuizQuestionType.ABCD)}
						<div class="flex justify-center pt-10 w-full">
							<p class="my-auto mr-2">Multiplier</p>
							<input
								type="number"
								max="5"
								min="0.1"
								step="0.1"
								class="w-20 bg-transparent rounded-lg text-lg border-2 border-gray-500 p-1 outline-hidden focus:shadow-2xl"
								bind:value={base_questions[selected_question].score_multiplier}
							/>
							<p class="inline-block"></p>
						</div>
					{/if}
				</div>
				<div class="flex justify-center py-5">
					<p>{type_to_name[String(data.questions[selected_question].type)]}</p>
				</div>
				<div class="flex justify-center w-full">
					{#if type === QuizQuestionType.ABCD || type === QuizQuestionType.CHECK}
						{#await import('$lib/editor/ABCDEditorPart.svelte')}
							<Spinner my_20={false} />
						{:then c}
							<c.default
								bind:data
								bind:selected_question
								check_choice={type === QuizQuestionType.CHECK}
								structure_locked={editing_variant !== undefined}
							/>
						{/await}
					{:else if type === QuizQuestionType.RANGE}
						<RangeEditor bind:selected_question bind:data />
					{:else if type === QuizQuestionType.VOTING}
						{#await import('$lib/editor/VotingEditorPart.svelte')}
							<Spinner my_20={false} />
						{:then c}
							<c.default
								bind:data
								bind:selected_question
								structure_locked={editing_variant !== undefined}
							/>
						{/await}
					{:else if type === QuizQuestionType.TEXT}
						{#await import('$lib/editor/TextEditorPart.svelte')}
							<Spinner my_20={false} />
						{:then c}
							<c.default
								bind:data
								bind:selected_question
								structure_locked={editing_variant !== undefined}
							/>
						{/await}
					{:else if type === QuizQuestionType.ORDER}
						{#await import('$lib/editor/OrderEditorPart.svelte')}
							<Spinner my_20={false} />
						{:then c}
							<c.default
								bind:data
								bind:selected_question
								structure_locked={editing_variant !== undefined}
							/>
						{/await}
					{/if}
				</div>
			</div>
		{/if}
	</div>
</div>

{#if advanced_options_open}
	<div
		class="fixed top-0 left-0 w-full h-full bg-black/60 flex"
		transition:fade|global={{ duration: 150 }}
	>
		<div
			class="w-1/4 h-1/3 m-auto bg-white dark:bg-gray-700 rounded-lg flex flex-col p-2 gap-2"
		>
			<h1 class="text-3xl mx-auto">{$t('editor.advanced_settings')}</h1>
			<label class="flex justify-around text-lg">
				<span class="my-auto">{$t('editor.hide_question_results')}</span>
				<input
					type="checkbox"
					bind:checked={base_questions[selected_question]['hide_results']}
				/>
			</label>
			<div class="mt-auto w-full">
				<BrownButton onclick={() => (advanced_options_open = false)}
					>{$t('words.close')}</BrownButton
				>
			</div>
		</div>
	</div>
{/if}
