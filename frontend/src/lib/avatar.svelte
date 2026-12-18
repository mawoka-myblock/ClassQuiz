<!--
SPDX-FileCopyrightText: 2026 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->
<script lang="ts">
	import BrownButton from '$lib/components/buttons/brown.svelte';
	import { fade, fly } from 'svelte/transition';
	import Spinner from '$lib/Spinner.svelte';
	import { getLocalization } from '$lib/i18n';

	let { av_url = $bindable(), data = $bindable() }: { av_url?: string; data: AvatarData } = $props();

	const { t } = getLocalization();

	interface AvatarData {
		skin_color: number;
		top_type: number;
		hair_color: number;
		facial_hair_type: number;
		facial_hair_color: number;
		mouth_type: number;
		eyebrow_type: number;
		accessories_type: number;
		hat_color: number;
		clothe_type: number;
		clothe_color: number;
		clothe_graphic_type: number;
	}

	enum TypeKey {
		skin_color = '',
		top_type = '',
		hair_color = '',
		facial_hair_type = '',
		facial_hair_color = '',
		mouth_type = '',
		eyebrow_type = '',
		accessories_type = '',
		hat_color = '',
		clothe_type = '',
		clothe_color = '',
		clothe_graphic_type = ''
	}
	const item_count: { [k: TypeKey]: number } = {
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

	const translation_map = {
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

	// synced to avatars.py in backend
	const GRAPHIC_SHIRT = 3;
	const HAIRLESS_FRIDA = 15; // LONG_HAIR_FRIDA hardcodes its hair color
	const HAT_COLOR_TOPS = [2, 3, 4, 5, 6, 7, 8]; // HAT, HIJAB, TURBAN, WINTER_HAT1-4
	const CLOTHES_WITHOUT_COLOR = [0, 1]; // BLAZER_SHIRT, BLAZER_SWEATER
	const step_conditions: Record<string, (d: typeof data) => boolean> = {
		hair_color: (d) => d.top_type >= 9 && d.top_type !== HAIRLESS_FRIDA,
		facial_hair_color: (d) => d.facial_hair_type !== 0,
		hat_color: (d) => HAT_COLOR_TOPS.includes(d.top_type),
		clothe_color: (d) => !CLOTHES_WITHOUT_COLOR.includes(d.clothe_type),
		clothe_graphic_type: (d) => d.clothe_type === GRAPHIC_SHIRT
	};

	const step_order = Object.keys(data);
	let index = $state(0);
	const active_steps = $derived(step_order.filter((key) => step_conditions[key]?.(data) ?? true));
	const current_key = $derived(active_steps[Math.min(index, active_steps.length - 1)]);
	let save_finished: undefined | boolean = $state(undefined);
	let finished = $state(false);

	const get_urlparams = (d: AvatarData): string => {
		return new URLSearchParams(d as unknown as Record<string, string>).toString();
	};
	const get_image_url = (input_data: AvatarData) => {
		av_url = `/api/v1/avatar/custom?${get_urlparams(input_data)}`;
	};

	$effect(() => {
		get_image_url(data);
	});

	const save_avatar = async () => {
		save_finished = false;
		const res = await fetch(`/api/v1/avatar/save?${get_urlparams(data)}`, {
			method: 'POST'
		});
		if (res.ok) {
			save_finished = true;
		}
	};
</script>

<div class="h-full">
	<div class="grid grid-cols-6 overflow-hidden h-full">
		<div class="border-r-4 border-black h-full">
			<img src={av_url} />
		</div>
		<div class="col-start-2 col-end-7 overflow-scroll">
			<div class="flex pl-2">
				<div class="mr-auto">
					<BrownButton
						onclick={() => {
							index = index - 1;
						}}
						disabled={index < 1}>{$t('words.back')}</BrownButton
					>
				</div>
				<div class="mx-auto">
					<h2 class="text-2xl">
						{translation_map[current_key]} ({index + 1}/{active_steps.length})
					</h2>
				</div>
				<div class="ml-auto">
					<BrownButton disabled={index < active_steps.length - 1}
						>{$t('words.finish')}</BrownButton
					>
				</div>
			</div>
			<div class="grid grid-cols-4">
				{#each Array.from(Array(item_count[current_key]).keys()) as key}
					<button
						class="hover:opacity-80 transition-all"
						aria-label="select character item"
						onclick={() => {
							data[current_key] = key;
							if (index < active_steps.length - 1) {
								index++;
							} else {
								save_finished = undefined;
								finished = true;
							}
						}}
					>
						<img
							src={get_image_url({ ...data, [current_key]: key })}
							in:fade|global={{ duration: 100 }}
						/>
					</button>
				{/each}
			</div>
		</div>
	</div>
</div>
