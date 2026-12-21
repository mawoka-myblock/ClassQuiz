<!--
SPDX-FileCopyrightText: 2026 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->

<script lang="ts">
	import BrownButton from '$lib/components/buttons/brown.svelte';
	import Spinner from '$lib/Spinner.svelte';
	import { fly } from 'svelte/transition';
	import { DEFAULT_COLORS, type EditorData, type PublicQuizTemplate } from '$lib/quiz_types';
	import tippy from 'svelte-tippy';
	import { getLocalization } from '$lib/i18n';

	let { data, template = $bindable() }: { data: EditorData; template?: PublicQuizTemplate } =
		$props();

	const { t } = getLocalization();

	let dropdown_open = $state(false);
	let templates: null | undefined | PublicQuizTemplate[] = $state(undefined); // undefined initial, null loading

	$effect(() => {
		if (!dropdown_open) return;
		templates = null;
		fetch('/api/v1/quiz-templates/list')
			.then((d) => d.json())
			.then((j) => (templates = j));
	});

	const apply_template = (templ: PublicQuizTemplate) => {
		dropdown_open = false;
		data.background_color = templ.template.background_color;
		data.background_image = templ.template.background_image;
		data.cover_image = templ.template.cover_image;
		for (const q of data.questions) {
			// We only take questions with 4 answers as the source for the template
			if (!Array.isArray(q.answers) || q.answers.length <= 1) {
				continue;
			}
			for (let i = 0; i < q.answers.length; i++) {
				if (!('color' in q.answers[i])) continue;
				q.answers[i].color = templ.template.answer_colors[i] ?? DEFAULT_COLORS[i];
			}
		}
		template = templ;
	};
</script>

<div
	class="relative"
	use:tippy={{
		content:
			'Templates only apply to this edit session, not the whole quiz. <br> <b>Selecting a template overwrites the current color choices!</b>',
		allowHTML: true,
		placement: 'right-end'
	}}
>
	<BrownButton onclick={() => (dropdown_open = !dropdown_open)}>
		{#if template?.title && template.title !== ''}
			{$t('editor.current_template', { title: template.title })}
		{:else}
			{$t('editor.select_template')}
		{/if}
		<!-- heroicons/chevron-down -->
		<svg
			aria-hidden="true"
			fill="none"
			stroke="currentColor"
			stroke-width="2"
			viewBox="0 0 24 24"
			xmlns="http://www.w3.org/2000/svg"
			class="ml-1 h-4 w-4 inline-block transition-transform"
			class:rotate-180={dropdown_open}
		>
			<path stroke-linecap="round" stroke-linejoin="round" d="m19.5 8.25-7.5 7.5-7.5-7.5" />
		</svg>
	</BrownButton>
	{#if dropdown_open}
		<div
			class="absolute left-1/2 top-full z-50 mt-2 -translate-x-1/2
                w-104 max-w-[80vw] max-h-96 overflow-y-auto
                bg-white dark:bg-gray-600 border border-gray-500 rounded-lg shadow-2xl"
			transition:fly={{ duration: 100, y: -10 }}
		>
			<p class="px-3 pt-3 text-sm font-semibold text-gray-600 dark:text-gray-300">
				{$t('words.template', { count: 2 })}
			</p>
			{#if templates === null}
				<div class="flex justify-center p-6">
					<Spinner my_20={false} />
				</div>
			{:else if templates}
				<div class="grid grid-cols-2 gap-2 p-3">
					{#if templates && templates.length === 0}
						<div class="p-6 text-center text-sm text-gray-600 dark:text-gray-300">
							<p class="font-medium">{$t('editor.no_templates_yet')}</p>
							<p class="mt-1">
								{$t('editor.no_templates_note')}
							</p>
						</div>
						<button
							onclick={() => {
								template = undefined;
								dropdown_open = false;
							}}
							type="button"
							class="text-left rounded-lg border border-gray-500 bg-gray-100 dark:bg-gray-500
                                p-2 flex flex-col gap-1.5 transition-all hover:shadow-2xl hover:-translate-y-0.5"
						>
							<svg
								class="h-24 w-fit m-auto"
								fill="none"
								stroke="currentColor"
								viewBox="0 0 24 24"
								xmlns="http://www.w3.org/2000/svg"
							>
								<path
									stroke-linecap="round"
									stroke-linejoin="round"
									stroke-width="2"
									d="M12 6v6m0 0v6m0-6h6m-6 0H6"
								/>
							</svg>
							<p class="truncate text-sm font-medium text-black dark:text-white">
								{$t('editor.add_new_template')}
							</p>
						</button>
					{:else}
						{#each templates as tmpl}
							<button
								onclick={() => apply_template(tmpl)}
								type="button"
								class="text-left rounded-lg border border-gray-500 bg-gray-100 dark:bg-gray-500
                                p-2 flex flex-col gap-1.5 transition-all hover:shadow-2xl hover:-translate-y-0.5"
							>
								<div
									class="h-24 rounded-md border border-black/10 overflow-hidden relative"
									style="background-color: {tmpl.template.background_color ??
										'#d6edc9'};
                                    background-image: {tmpl.template.background_image
										? `url("/api/v1/storage/download/${tmpl.template.background_image}")`
										: 'unset'};
                                    background-repeat: no-repeat;
                                    background-size: 100% 100%;"
								>
									<div
										class="absolute bottom-2 left-2 right-2 grid grid-cols-2 grid-rows-2 gap-1"
									>
										{#each tmpl.template.answer_colors as color, i}
											<div
												class="h-4 rounded-sm shadow"
												style="background-color: {color ??
													DEFAULT_COLORS[i]}"
											></div>
										{/each}
									</div>
								</div>
								<p class="truncate text-sm font-medium text-black dark:text-white">
									{tmpl.title}
								</p>
							</button>
						{/each}
					{/if}
				</div>
			{/if}
		</div>
	{/if}
</div>
