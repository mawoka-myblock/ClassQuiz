<!--
SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->

<script lang="ts">
	import type { EditorData, PublicQuizTemplate } from '$lib/quiz_types';
	import { getLocalization } from '$lib/i18n';
	import Spinner from '$lib/Spinner.svelte';
	import { createTippy } from 'svelte-tippy';
	import { get_quiz_language, QUIZ_LANGUAGES } from '$lib/editor/quiz-languages';
	import {
		remove_language as remove_language_data,
		seed_language
	} from '$lib/editor/translations';
	import SaveTemplate from '$lib/editor/templates/save.svelte';
	import SelectTemplate from '$lib/editor/templates/select_template.svelte';

	const { t } = getLocalization();

	let uppyOpen = $state(false);
	let bg_uppy_open = $state(false);

	interface Props {
		edit_id: string;
		data: EditorData;
		template_data?: PublicQuizTemplate
	}

	let { edit_id = $bindable(), data = $bindable(), template_data = $bindable() }: Props = $props();

	let custom_bg_color = $state(Boolean(data.background_color));
	const tippy = createTippy({
		arrow: true,
		animation: 'perspective-subtle'
	});

	$effect(() => {
		data.background_color = custom_bg_color ? data.background_color : undefined;
	});

	let selected_default_language = $state(data.default_language ?? '');
	let selected_add_language = $state('');

	const translated_languages = $derived(Object.keys(data.translations ?? {}));

	const add_language = () => {
		if (selected_add_language === '') {
			return;
		}
		seed_language(data, selected_add_language);
		selected_add_language = '';
	};

	const change_default_language = () => {
		const code = selected_default_language;
		if (code === '') {
			// disabling translations entirely
			if (
				translated_languages.length > 0 &&
				!confirm($t('editor.translations_disable_warning'))
			) {
				selected_default_language = data.default_language ?? '';
				return;
			}
			data.default_language = undefined;
			data.translations = undefined;
			data.meta_translations = undefined;
			selected_add_language = '';
			return;
		}
		if (data.translations != null && data.translations[code] !== undefined) {
			if (!confirm($t('editor.default_language_conflict'))) {
				selected_default_language = data.default_language ?? '';
				return;
			}
			remove_language(code);
		}
		data.default_language = code;
	};

	const remove_language = (language_code: string) => {
		remove_language_data(data, language_code);
	};

	const language_label = (code: string): string => {
		return get_quiz_language(code)?.name ?? code;
	};

	const additional_languages = $derived(
		QUIZ_LANGUAGES.filter((language) => !translated_languages.includes(language.code))
	);
</script>

<div class="w-full h-full pb-20 px-20">
	<div
		class="rounded-lg bg-white w-full h-full border-gray-500 dark:bg-gray-700 flex flex-col overflow-hidden"
	>
		<div class="h-fit bg-gray-300 rounded-t-lg dark:bg-gray-500 shrink-0 grid grid-cols-3">
			<div class="flex align-middle p-4 gap-3">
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
			<div class="mx-auto my-auto">
				<SelectTemplate {data} bind:template={template_data} />
			</div>
			<div class="ml-auto my-auto mr-4">
				<SaveTemplate {data} bind:template={template_data} />
			</div>
		</div>
		<div
			class="dark:bg-gray-700 flex-1 min-h-0 overflow-y-auto"
			style="background-repeat: no-repeat;background-size: 100% 100%;background-image: {data.background_image
				? `url("/api/v1/storage/download/${data.background_image}")`
				: `unset`}"
		>
			<div class="flex justify-center pt-6 w-full">
				{#await import('$lib/inline-editor.svelte')}
					<Spinner my_20={false} />
				{:then c}
					<c.default bind:text={data.title} />
				{/await}
			</div>
			<div class="flex justify-center pt-6 w-full max-h-32">
				<textarea
					placeholder="Description"
					bind:value={data.description}
					class="p-3 rounded-lg border-gray-500 border text-center w-1/3 h-20 resize-none dark:bg-gray-500 outline-hidden focus:shadow-2xl transition-all"
				></textarea>
			</div>

			{#if data.cover_image != undefined && data.cover_image !== ''}
				<div class="flex justify-center pt-6 w-full max-h-72">
					<img
						src="/api/v1/storage/download/{data.cover_image}"
						alt="not available"
						class="max-h-72 h-auto w-auto"
						oncontextmenu={(e: Event) => {
							e.preventDefault();
							data.cover_image = null;
						}}
					/>
				</div>
			{:else}
				{#await import('$lib/editor/uploader.svelte')}
					<Spinner my_20={false} />
				{:then c}
					<c.default bind:modalOpen={uppyOpen} {data} video_upload={false} />
				{/await}
			{/if}
			<div class="pt-6 w-full flex justify-center">
				<button
					type="button"
					onclick={() => {
						data.public = !data.public;
					}}
					class="text-center w-fit"
				>
					{#if data.public}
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
								d="M3.055 11H5a2 2 0 012 2v1a2 2 0 002 2 2 2 0 012 2v2.945M8 3.935V5.5A2.5 2.5 0 0010.5 8h.5a2 2 0 012 2 2 2 0 104 0 2 2 0 012-2h1.064M15 20.488V18a2 2 0 012-2h3.064M21 12a9 9 0 11-18 0 9 9 0 0118 0z"
							/>
						</svg>
						<span>{$t('words.public')}</span>
					{:else}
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
								d="M13.875 18.825A10.05 10.05 0 0112 19c-4.478 0-8.268-2.943-9.543-7a9.97 9.97 0 011.563-3.029m5.858.908a3 3 0 114.243 4.243M9.878 9.878l4.242 4.242M9.88 9.88l-3.29-3.29m7.532 7.532l3.29 3.29M3 3l3.59 3.59m0 0A9.953 9.953 0 0112 5c4.478 0 8.268 2.943 9.543 7a10.025 10.025 0 01-4.132 5.411m0 0L21 21"
							/>
						</svg>
						<span>{$t('words.private')}</span>
					{/if}
				</button>
			</div>
			<div class="pt-6 w-full flex justify-center">
				<div class="grid grid-cols-3 w-fit h-fit gap-4">
					<div
						class="max-w-full transition-all"
						class:opacity-50={custom_bg_color}
						use:tippy={{ content: 'use the standard background', placement: 'left' }}
					>
						<div
							class="bg-gray-200 rounded-lg w-full h-full p-1"
							class:pointer-events-none={custom_bg_color}
						>
							<span class="inline-block w-full h-full bg-[#d6edc9] dark:bg-[#4e6e58]"
							></span>
						</div>
					</div>
					<div>
						<label
							for="large-toggle"
							class="inline-flex relative items-center cursor-pointer"
						>
							<input
								type="checkbox"
								bind:checked={custom_bg_color}
								id="large-toggle"
								class="sr-only peer"
							/>
							<span
								class="w-14 h-7 bg-gray-200 peer-focus:outline-hidden peer-focus:ring-4 peer-focus:ring-blue-300 dark:peer-focus:ring-blue-800 rounded-full peer dark:bg-gray-800 peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-0.5 after:left-[4px] after:bg-white after:border-gray-300 after:border after:rounded-full after:h-6 after:w-6 after:transition-all dark:border-gray-600 peer-checked:bg-blue-600"
							></span>
						</label>
					</div>
					<div
						class:opacity-50={!custom_bg_color}
						class="transition-all"
						use:tippy={{ content: 'Use your own background color', placement: 'right' }}
					>
						<input
							class:pointer-events-none={!custom_bg_color}
							type="color"
							class="rounded-lg p-1 min-h-full hover:cursor-pointer border-black border"
							bind:value={data.background_color}
						/>
					</div>
				</div>
			</div>
			<div class="flex justify-center pt-6">
				<h3>{$t('editor.bg_image')}</h3>
			</div>
			<div class="w-full flex justify-center -mt-8">
				{#if data.background_image}
					<button
						onclick={() => {
							data.background_image = undefined;
						}}
						class="mt-10 bg-red-500 p-2 rounded-lg border-2 border-black transition hover:bg-red-400"
						>Remove Background-Image
					</button>
				{:else}
					{#await import('$lib/editor/uploader.svelte')}
						<div class="pt-6">
							<Spinner my_20={false} />
						</div>
					{:then c}
						<c.default
							bind:modalOpen={bg_uppy_open}
							{data}
							selected_question={-1}
							video_upload={false}
						/>
					{/await}
				{/if}
			</div>

			<div class="flex justify-center pt-6">
				<h3>{$t('editor.translations_title')}</h3>
			</div>
			<div class="w-full flex justify-center pb-6">
				<div class="w-full max-w-lg flex flex-col gap-2 text-center px-4">
					<p class="text-xs text-gray-600 dark:text-gray-300">
						{$t('editor.translations_hint')}
					</p>
					<p class="text-gray-600 dark:text-gray-300">
						<a
							href="/docs/features/translation"
							target="_blank"
							class="font-bold text-blue-400 underline">{$t('editor.visit_docs')}</a
						>
					</p>
					<div class="flex items-center justify-center gap-3">
						<label
							for="default-language"
							class="font-semibold text-sm dark:text-white whitespace-nowrap"
						>
							{$t('editor.default_language')}:
						</label>
						<select
							id="default-language"
							bind:value={selected_default_language}
							onchange={change_default_language}
							class="p-1.5 rounded-lg border border-gray-500 bg-white dark:bg-gray-500 dark:text-white outline-hidden focus:shadow-2xl transition-all"
						>
							<option value="">{$t('editor.default_language_not_set')}</option>
							{#each QUIZ_LANGUAGES as language}
								<option value={language.code}>{language.name}</option>
							{/each}
						</select>
					</div>
					{#if data.default_language}
						<div class="flex flex-wrap items-center justify-center gap-2">
							{#each translated_languages as language_code}
								<span
									class="flex items-center gap-1 px-3 py-1 rounded-lg border border-gray-500 bg-gray-100 dark:bg-gray-500 dark:text-white text-sm"
								>
									{language_label(language_code)}
									<button
										type="button"
										onclick={() => remove_language(language_code)}
										class="font-bold hover:text-red-600 transition"
										aria-label={$t('editor.remove_language')}
									>
										×
									</button>
								</span>
							{/each}
							{#if additional_languages.length > 0}
								<select
									bind:value={selected_add_language}
									onchange={add_language}
									class="p-1.5 rounded-lg border border-gray-500 bg-white dark:bg-gray-500 dark:text-white text-sm outline-hidden focus:shadow-2xl transition-all"
								>
									<option value="" disabled>{$t('editor.add_language')}</option>
									{#each additional_languages as language}
										<option value={language.code}>{language.name}</option>
									{/each}
								</select>
							{/if}
						</div>
						<p class="text-xs text-gray-600 dark:text-gray-300">
							{$t('editor.translations_copy_hint')}
						</p>
					{/if}
				</div>
			</div>
		</div>
	</div>
</div>
