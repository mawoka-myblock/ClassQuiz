<!--
SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->

<script lang="ts">
	import type { Markdown } from '$lib/quiztivity/types';
	import { render_markdown } from '$lib/quiztivity/sanitize';
	import { browser } from '$app/environment';

	interface Props {
		data: Markdown | undefined;
	}

	let { data }: Props = $props();

	let rendered_html = $derived(browser ? render_markdown(data.markdown ?? '') : '');
</script>

<div class="prose dark:prose-invert">
	{@html rendered_html}
</div>
