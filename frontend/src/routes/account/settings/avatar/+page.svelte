<!--
SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->

<script lang="ts">
	import BrownButton from '$lib/components/buttons/brown.svelte';
	import { fade, fly } from 'svelte/transition';
	import { bounceOut } from 'svelte/easing';
	import Spinner from '$lib/Spinner.svelte';
	import { getLocalization } from '$lib/i18n';
	import Avatar from '$lib/avatar.svelte';
	import { get_urlparams, type AvatarKey } from '$lib/avatar_render';

	const { t } = getLocalization();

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
	let save_finished: undefined | boolean = $state(undefined);
	let finished = $state(false);
	const get_image_url = (input_data: Record<AvatarKey, number>) => {
		return `/api/v1/avatar/custom?${get_urlparams(input_data)}`;
	};

	let image_url: string | undefined = $state();

	const save_avatar = async () => {
		save_finished = false;
		const res = await fetch(`/api/v1/avatar/save?${get_urlparams(data)}`, {
			method: 'POST'
		});
		if (res.ok) {
			save_finished = true;
		}
	};

	const finish = () => {
		finished = true;
	};
</script>

{#key finished}
	<Avatar bind:data bind:av_url={image_url} {finish} />
{/key}
{#if finished}
	<div
		class="fixed top-0 left-0 w-full h-full z-30 bg-black/90 flex justify-center flex-col"
		out:fade|global={{ duration: 200 }}
		in:fade|global={{ duration: 300 }}
	>
		<h1 class="m-auto text-4xl" in:fade|global={{ delay: 3500 }}>
			{$t('avatar_settings.thats_you')}
		</h1>
		<img
			class="m-auto w-1/2 h-1/2 z-20"
			src={get_image_url(data)}
			alt="avatar"
			in:fly|global={{ delay: 500, duration: 4000, y: -500, easing: bounceOut }}
		/>
		<div class="m-auto grid grid-cols-2 gap-4" in:fade|global={{ delay: 3500 }}>
			<BrownButton
				onclick={() => {
					finished = false;
				}}>{$t('avatar_settings.start_over')}</BrownButton
			>
			<BrownButton onclick={save_avatar} flex={true} disabled={save_finished === true}>
				{#if save_finished === undefined}{$t('words.save')}
				{:else if save_finished === true}
					<svg
						class="h-6 w-6"
						aria-hidden="true"
						fill="none"
						stroke="currentColor"
						stroke-width="2"
						viewBox="0 0 24 24"
						xmlns="http://www.w3.org/2000/svg"
					>
						<path d="M5 13l4 4L19 7" stroke-linecap="round" stroke-linejoin="round" />
					</svg>
				{:else if save_finished === false}
					<Spinner my_20={false} />
				{/if}
			</BrownButton>
			<BrownButton href="/account/settings">{$t('avatar_settings.go_back')}</BrownButton>
			<BrownButton
				onclick={() => {
					finished = false;
				}}>{$t('words.close')}</BrownButton
			>
		</div>
	</div>
{/if}
