<!--
SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->

<script lang="ts">
	import { run } from 'svelte/legacy';

	import {
		BalloonEditor,
		Essentials,
		Autoformat,
		Bold,
		Italic,
		Paragraph,
		TextTransformation,
		Superscript,
		Subscript,
		Strikethrough
	} from 'ckeditor5';
	import 'ckeditor5/ckeditor5.css';

	import { onMount } from 'svelte';
	interface Props {
		// import Autoformat from "@ckeditor/ckeditor5-autoformat/src/autoformat"
		text?: string;
	}

	let { text = $bindable('') }: Props = $props();

	let html_el: HTMLDivElement | undefined = $state();
	let editor: BalloonEditor | undefined;
	let last_editor_data: string | undefined = undefined;

	run(() => {
		text = text.replace('<p>', '').replace('</p>', '');
	});

	onMount(() => {
		class Editor extends BalloonEditor {
			static builtinPlugins = [
				Essentials,
				Autoformat,
				Bold,
				Italic,
				Paragraph,
				TextTransformation,
				Strikethrough,
				Subscript,
				Superscript
			];

			static defaultConfig = {
				language: 'en'
			};
		}
		// BalloonEditor.builtinPlugins = [Strikethrough]
		Editor.create({
			root: { element: html_el },
			licenseKey: 'GPL',
			// plugins: [Strikethrough],
			config: {
				enterMode: BalloonEditor.ENTER_DIV,
				shiftEnterMode: BalloonEditor.ENTER_BR
			},
			toolbar: [
				'bold',
				'italic',
				'strikethrough',
				'superscript',
				'subscript',
				'|',
				'undo',
				'redo'
			]
		})
			.then((newEditor) => {
				editor = newEditor;
				editor.setData(text ?? '');
				last_editor_data = editor.getData();
				editor.model.document.on('change:data', triggerChange);
			})
			.catch((error) => {
				console.error('There was a problem initializing the editor.', error);
			});
	});

	const triggerChange = () => {
		const current_data = editor!.getData();
		if (current_data === last_editor_data) {
			return;
		}
		last_editor_data = current_data;
		text = current_data.replace('<p>', '').replace('</p>', '');
	};

	$effect(() => {
		const value = text ?? '';
		if (!editor) {
			return;
		}
		if (editor.getData() === `<p>${value}</p>`) {
			last_editor_data = editor.getData();
			return;
		}
		editor.setData(value);
		last_editor_data = editor.getData();
	});
</script>

<div class="w-fit rounded-lg border-gray-500 border">
	<div
		bind:this={html_el}
		contenteditable="true"
		class="rounded-lg border-gray-500 border text-center w-fit h-fit resize-none dark:[--ck-editor-editable-background:var(--color-gray-500)] min-w-[5rem] dark:text-white"
	></div>
</div>

<style>
	:global(.ck-powered-by) {
		display: none;
	}
</style>
