<!--
SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->

<script lang="ts">
	import { onMount } from 'svelte';
	import { getLocalization } from '$lib/i18n';

	const { t } = getLocalization();

	import { fly } from 'svelte/transition';
	import confetti from 'canvas-confetti';
	import { id_string_to_data, render_avatar } from '$lib/avatar_render';
	interface Props {
		data: any;
		username?: any;
		show_final_results: boolean;
		username_avatar_map: undefined | { [username: string]: string };
	}

	let { data = $bindable(), username, show_final_results, username_avatar_map }: Props = $props();

	let player_names = $derived(
		Object.keys(data).sort((a, b) => {
			const scoreA = parseFloat(data[a]) || 0;
			const scoreB = parseFloat(data[b]) || 0;
			return scoreB - scoreA;
		})
	);

	let player_count_max_five = $derived(player_names.length >= 5 ? 5 : player_names.length);

	let canvas: HTMLCanvasElement | undefined = $state();
	onMount(() => {
		setTimeout(
			() => {
				confetti.create(canvas, {
					resize: true,
					useWorker: true
				});
				confetti({ particleCount: 500, spread: 250, gravity: 0.8 });
			},
			player_count_max_five * 1200 - 800 + 500
		);
	});
</script>

{#if show_final_results}
	{#if username_avatar_map && Object.keys(username_avatar_map).length > 1}
		<div
			class="grid grid-cols-5 h-[60vh] gap-2 px-2 max-w-2/3 mx-auto"
			style="grid-template-columns: repeat({player_count_max_five}, minmax(0, 1fr));"
		>
			{#each player_names as player, i}
				{#if i <= player_count_max_five - 1}
					<div
						class="flex flex-col mt-auto"
						style="height: {100 - 10 * i}%"
						in:fly|global={{
							y: -300,
							delay: player_count_max_five * 1200 - (i + 1) * 1000
						}}
					>
						<p class="mx-auto text-2xl mb-4">{player}</p>
						<div class="block [&_svg]:block [&_svg]:w-auto [&_svg]:h-auto mx-auto">
							{@html render_avatar(id_string_to_data(username_avatar_map[player]))}
						</div>
						<div class="flex bg-black h-full rounded-t-lg">
							<p class="mx-auto mt-auto mb-4 text-2xl">
								{data[player]}
							</p>
						</div>
						<p class="mx-auto text-3xl">{i + 1}</p>
					</div>
				{/if}
			{/each}
		</div>
	{:else}
		<div class="flex h-full flex-row w-full mt-20">
			<div class="m-auto">
				{#each player_names as player, i}
					{#if i <= player_count_max_five - 1}
						<p
							in:fly|global={{
								y: -300,
								delay: player_count_max_five * 1200 - (i + 1) * 1000
							}}
							style="font-size: {player_count_max_five - i / 2}rem"
							class="text-center"
						>
							{$t('play_page.final_result_rank', {
								place: i + 1,
								username: player,
								points: data[player]
							})}
						</p>
					{/if}
				{/each}
			</div>
		</div>
	{/if}

	{#if data[username]}
		<div class="fixed bottom-0 left-0 flex justify-center w-full mb-6">
			<div class="mx-auto p-2 border-[#B07156] border-4 rounded-sm">
				<p class="text-center">
					{$t('play_page.your_score', { score: data[username] })}
				</p>
				{#each player_names as player, i}
					{#if player === username}
						<p class="text-center">
							{$t('play_page.your_place', { place: i + 1 })}
						</p>
					{/if}
				{/each}
			</div>
		</div>
	{/if}
	<canvas bind:this={canvas}></canvas>
{/if}
