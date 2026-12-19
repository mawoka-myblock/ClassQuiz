<!--
SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->

<script lang="ts">
	import {
		data_to_id_string,
		id_string_to_data,
		render_avatar,
		type AvatarKey
	} from '$lib/avatar_render';
	import BrownButton from '$lib/components/buttons/brown.svelte';
	import { getLocalization } from '$lib/i18n';

	const { t } = getLocalization();

	interface Props {
		title: string;
		description: string;
		cover_image: string | undefined;
		avatar: undefined | string;
		avatar_enabled: boolean;
		update_avatar: () => void;
	}

	let {
		title,
		description,
		cover_image,
		avatar = $bindable(),
		avatar_enabled,
		update_avatar
	}: Props = $props();

	let data: Record<AvatarKey, number> = $state({
		skin_color: 0,
		top_type: 0,
		hair_color: 0,
		facial_hair_type: 0,
		facial_hair_color: 0,
		mouth_type: 0,
		eyebrow_type: 0,
		accessories_type: 0,
		hat_color: 0,
		clothe_type: 0,
		clothe_color: 0,
		clothe_graphic_type: 0
	});
	let editor_opened = $state(false);

	const finish = () => {
		editor_opened = false;
		avatar = data_to_id_string(data);
		update_avatar();
	};
</script>

<div class="flex flex-col justify-center w-screen h-screen">
	{#if avatar && avatar_enabled}
		{#await import('$lib/avatar.svelte')}
			Loading avatar...
		{:then AvatarSelector}
			{#if editor_opened}
				<div class="z-200">
					<AvatarSelector.default bind:data {finish} />
				</div>
			{/if}
		{/await}
		<div class="mx-auto relative">
			<div class="absolute top-0 right-0">
				<BrownButton
					onclick={() => {
						editor_opened = true;
					}}>{$t('words.edit')}</BrownButton
				>
			</div>
			<div class="z-0">
				{@html render_avatar(id_string_to_data(avatar))}
			</div>
		</div>
	{/if}
	<h1 class="text-7xl text-center">{@html title}</h1>
	<p class="text-3xl pt-8 text-center">{@html description}</p>
	{#if cover_image}
		<div class="flex justify-center align-middle items-center">
			<div class="h-[30vh] m-auto w-auto mt-12">
				<img
					class="max-h-full max-w-full block"
					src="/api/v1/storage/download/{cover_image}"
					alt="Not provided"
				/>
			</div>
		</div>
	{/if}
</div>
