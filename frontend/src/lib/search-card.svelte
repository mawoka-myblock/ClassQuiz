<!--
SPDX-FileCopyrightText: 2026 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->

<script lang="ts">
	import { getLocalization } from '$lib/i18n';
	import { createTippy } from 'svelte-tippy';

	const { t } = getLocalization();
	import ImportedOrNot from '$lib/view_quiz/imported_or_not.svelte';
	let {
		quiz
	}: {
		quiz: {
			title: string;
			id: string;
			imported_from_kahoot?: boolean;
			description: string;
			user: string;
			languages?: string[];
		};
	} = $props();

	const tippy = createTippy({
		arrow: true,
		animation: 'perspective-subtle',
		placement: 'bottom'
	});
</script>

<div class="flex justify-center">
	<a href="/view/{quiz.id}" class="h-max w-fit">
		<div
			class="max-w-md py-4 px-8 bg-white shadow-lg rounded-lg my-20 dark:bg-slate-800 relative"
		>
			<div>
				<div class="flex w-full items-center">
					<h2
						class="text-gray-800 dark:text-gray-200 text-3xl font-semibold truncate pr-2"
					>
						{@html quiz.title}
					</h2>
					<span class="inline-block ml-auto">
						<ImportedOrNot imported={quiz.imported_from_kahoot} />
					</span>
				</div>
				<p
					class="mt-2 text-gray-600 dark:text-gray-300 break-all overflow-hidden text-ellipsis max-h-[4.5rem] block"
				>
					{@html quiz.description}
				</p>
			</div>
			<div class="flex mt-4">
				<span
					>{#if quiz.imported_from_kahoot === true}
						{$t('explore_page.imported_by')}
					{:else}
						{$t('explore_page.made_by')}
					{/if}
					{@html quiz.user}</span
				>
			</div>
			{#if quiz.languages}
				<div
					use:tippy={{ content: `Available languages: ${quiz.languages.join(', ')}` }}
					class="absolute -top-4 -right-4 w-fit h-fit bg-green-800 rounded-full p-1 text-sm shadow-lg"
				>
					<span>i18n</span>
				</div>
			{/if}
		</div>
	</a>
</div>
