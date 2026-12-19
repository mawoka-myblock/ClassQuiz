<!--
SPDX-FileCopyrightText: 2026 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->
<script lang="ts">
	import BrownButton from '$lib/components/buttons/brown.svelte';
	import { getLocalization } from '$lib/i18n';
	import { get_urlparams, render_avatar, type AvatarData, type AvatarKey } from './avatar_render';

	let {
		av_url = $bindable(),
		data = $bindable(),
		finish
	}: { av_url?: string; data: AvatarData; finish?: () => void } = $props();

	const { t } = getLocalization();

	const item_count: Record<AvatarKey, number> = {
		skin_color: 7,
		top_type: 35,
		hair_color: 10,
		facial_hair_type: 6,
		facial_hair_color: 10,
		mouth_type: 12,
		eyebrow_type: 13,
		accessories_type: 7,
		hat_color: 15,
		clothe_type: 9,
		clothe_color: 15,
		clothe_graphic_type: 11
	};

	const translation_map: Record<AvatarKey, string> = {
		skin_color: $t('avatar_settings.skin_color'),
		top_type: $t('avatar_settings.top_type'),
		hair_color: $t('avatar_settings.hair_color'),
		facial_hair_type: $t('avatar_settings.facial_hair_type'),
		facial_hair_color: $t('avatar_settings.facial_hair_color'),
		mouth_type: $t('avatar_settings.mouth_type'),
		eyebrow_type: $t('avatar_settings.eyebrow_type'),
		accessories_type: $t('avatar_settings.accessories_type'),
		hat_color: $t('avatar_settings.hat_color'),
		clothe_type: $t('avatar_settings.clothe_type'),
		clothe_color: $t('avatar_settings.clothe_color'),
		clothe_graphic_type: $t('avatar_settings.clothe_graphic_type')
	};

	const GRAPHIC_SHIRT = 3;
	const HAIRLESS_FRIDA = 15; // LONG_HAIR_FRIDA hardcodes its hair color
	const HAT_COLOR_TOPS = [2, 3, 4, 5, 6, 7, 8]; // HAT, HIJAB, TURBAN, WINTER_HAT1-4
	const CLOTHES_WITHOUT_COLOR = [0, 1]; // BLAZER_SHIRT, BLAZER_SWEATER
	const step_conditions: Partial<Record<AvatarKey, (d: AvatarData) => boolean>> = {
		hair_color: (d) => d.top_type >= 9 && d.top_type !== HAIRLESS_FRIDA,
		facial_hair_color: (d) => d.facial_hair_type !== 0,
		hat_color: (d) => HAT_COLOR_TOPS.includes(d.top_type),
		clothe_color: (d) => !CLOTHES_WITHOUT_COLOR.includes(d.clothe_type),
		clothe_graphic_type: (d) => d.clothe_type === GRAPHIC_SHIRT
	};

	const step_order = Object.keys(data) as AvatarKey[];
	let index = $state(0);
	const active_steps = $derived(step_order.filter((key) => step_conditions[key]?.(data) ?? true));
	const current_key: AvatarKey = $derived(active_steps[Math.min(index, active_steps.length - 1)]);

	const get_image_url = (input_data: AvatarData): string => {
		return `/api/v1/avatar/custom?${get_urlparams(input_data)}`;
	};

	$effect(() => {
		av_url = get_image_url(data);
	});
</script>

<div
	class="fixed lg:top-1/6 lg:left-1/4 lg:h-4/6 lg:w-2/4 top-0 l-0 h-screen w-screen bg-black/80 rounded-lg p-1 shadow-lg"
>
	<div class="overflow-scroll w-full h-full">
		<div class="grid grid-cols-3">
			<div class="mr-auto">
				<BrownButton
					onclick={() => {
						index = index - 1;
					}}
					disabled={index < 1}>{$t('words.back')}</BrownButton
				>
			</div>
			<div class="mx-auto">
				<h2 class="text-2xl text-center">
					{translation_map[current_key]} ({index + 1}/{active_steps.length})
				</h2>
			</div>
			<div class="ml-auto">
				<BrownButton
					disabled={index < active_steps.length - 1}
					onclick={() => {
						finish ? finish() : undefined;
					}}>{$t('words.finish')}</BrownButton
				>
			</div>
		</div>
		<div
			class="grid gap-2 w-full
                grid-cols-[repeat(auto-fit,minmax(12rem,1fr))]
                [&_svg]:block [&_svg]:w-full [&_svg]:h-auto"
		>
			{#each Array.from(Array(item_count[current_key]).keys()) as key}
				<button
					class="hover:opacity-80 transition-all mx-auto"
					aria-label="select character item"
					onclick={() => {
						data[current_key] = key;
						if (index < active_steps.length - 1) {
							index++;
						} else {
							finish ? finish() : undefined;
						}
					}}
				>
					{#key current_key}
						<div>
							{@html render_avatar({ ...data, [current_key]: key })}
						</div>
					{/key}
				</button>
			{/each}
		</div>
	</div>
</div>
