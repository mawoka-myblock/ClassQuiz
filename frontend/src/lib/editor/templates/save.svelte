<!--
SPDX-FileCopyrightText: 2026 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->

<script lang="ts">
	import {
		type EditorData,
		type QuizTemplate,
		type PublicQuizTemplate,
		DEFAULT_COLORS
	} from '$lib/quiz_types';
	import BrownButton from '$lib/components/buttons/brown.svelte';
	import { is_id } from '$lib/ids';
	import tippy from 'svelte-tippy';
	import { getLocalization } from '$lib/i18n';

	let { data, template = $bindable() }: { data: EditorData; template?: PublicQuizTemplate } =
		$props();

	const { t } = getLocalization();

	let save_clicked = $state(false);
	let title = $state('');
	let saved_succesfully = $state(false);

	let is_edit = $derived(template && template.id);

	const editor_to_template = (d: EditorData): QuizTemplate | null => {
		let answer_colors = [null, null, null, null];
		for (const q of d.questions) {
			// We only take questions with 4 answers as the source for the template
			if (!Array.isArray(q.answers) || q.answers.length !== 4) {
				continue;
			}
			answer_colors = q.answers.slice(0, 4).map((a, i) => a.color ?? DEFAULT_COLORS[i]);
			break;
		}
		if (answer_colors[0] === null) {
			return null;
		}
		return {
			background_color: d.background_color,
			background_image: d.background_image,
			cover_image: d.cover_image,
			answer_colors
		};
	};
	let template_available = $derived(editor_to_template(data));

	const delete_template = async () => {
		const templ_id = template?.id;
		if (is_edit && templ_id && !is_id(templ_id)) return;
		const res = await fetch(`/api/v1/quiz-templates/${templ_id}`, {
			method: 'DELETE'
		});
		if (!res.ok) {
			alert('Deleting template failed :/');
			return;
		}
		template = undefined;
	};

	const save_template = async () => {
		let templ = editor_to_template(data);
		let res;
		if (is_edit && template?.id) {
			if (!is_id(template.id)) return;
			res = await fetch(`/api/v1/quiz-templates/${template.id}`, {
				method: 'PUT',
				headers: {
					'Content-Type': 'application/json'
				},
				body: JSON.stringify({ template: templ, title })
			});
		} else {
			// create a new template
			res = await fetch('/api/v1/quiz-templates/create', {
				method: 'POST',
				headers: {
					'Content-Type': 'application/json'
				},
				body: JSON.stringify({ template: templ, title })
			});
		}

		if (res.ok) {
			save_clicked = false;
			saved_succesfully = true;
			const templ_server = await res.json();
			template = templ_server;
			setTimeout(() => {
				saved_succesfully = false;
			}, 2000);
		} else {
			alert('Saving the template failed :/');
		}
	};
</script>

<div class="flex flex-row gap-2" onfocusout={() => (save_clicked = false)}>
	{#if save_clicked}
		<input type="text" class="bg-black/60 p-1 rounded-lg outline-none" bind:value={title} />
		<BrownButton
			onclick={save_template}
			disabled={title.length < 3}
			type="button"
			onmousedown={(e) => e.preventDefault()}
		>
			{#if is_edit}
				{$t('words.update')}
			{:else}
				{$t('words.save')}
			{/if}</BrownButton
		>
	{:else if is_edit}
		<div class="flex flex-row gap-2 h-fit">
			<div use:tippy={{ content: 'Update selected template' }}>
				<BrownButton
					onclick={() => {
						save_clicked = true;
						title = template?.title ?? '';
					}}
					disabled={saved_succesfully || !template_available}
				>
					{#if saved_succesfully}
						{$t('editor.updated_successfully')}
					{:else}
						{$t('words.update')}
					{/if}</BrownButton
				>
			</div>
			<div
				class="h-fit my-auto"
				use:tippy={{ content: 'Delete <b>template</b>, not quiz', allowHTML: true }}
			>
				<BrownButton arialabel="Delete quiz template" onclick={delete_template}
					><!-- heroicons/Trash -->
					<svg
						class="h-5 w-fit"
						data-slot="icon"
						aria-hidden="true"
						fill="none"
						stroke-width="1.5"
						stroke="currentColor"
						viewBox="0 0 24 24"
						xmlns="http://www.w3.org/2000/svg"
					>
						<path
							d="m14.74 9-.346 9m-4.788 0L9.26 9m9.968-3.21c.342.052.682.107 1.022.166m-1.022-.165L18.16 19.673a2.25 2.25 0 0 1-2.244 2.077H8.084a2.25 2.25 0 0 1-2.244-2.077L4.772 5.79m14.456 0a48.108 48.108 0 0 0-3.478-.397m-12 .562c.34-.059.68-.114 1.022-.165m0 0a48.11 48.11 0 0 1 3.478-.397m7.5 0v-.916c0-1.18-.91-2.164-2.09-2.201a51.964 51.964 0 0 0-3.32 0c-1.18.037-2.09 1.022-2.09 2.201v.916m7.5 0a48.667 48.667 0 0 0-7.5 0"
							stroke-linecap="round"
							stroke-linejoin="round"
						></path>
					</svg></BrownButton
				>
			</div>
		</div>
	{:else}
		<div
			use:tippy={{
				content: !template_available
					? $t('editor.template_save_note')
					: $t('editor.template_save_note_okay')
			}}
		>
			<BrownButton
				onclick={() => (save_clicked = true)}
				disabled={saved_succesfully || !template_available}
			>
				{#if saved_succesfully}
					{$t('editor.saved_successfully')}
				{:else}
					{$t('editor.save_as_template')}
				{/if}</BrownButton
			>
		</div>
	{/if}
</div>
