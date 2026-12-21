<!--
SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->

<script lang="ts">
	import VotingResults from './voting_results.svelte';
	import { flip } from 'svelte/animate';
	import { fly } from 'svelte/transition';
	import { onMount } from 'svelte';
	import { getLocalization } from '$lib/i18n';
	import type { Question } from '$lib/quiz_types';
	import { QuizQuestionType } from '$lib/quiz_types';
	import { id_string_to_data, render_avatar } from '$lib/avatar_render';

	const { t } = getLocalization();

	interface Props {
		data: any;
		question: Question;
		new_data: Array<{
			username: string;
			answer: string;
			right: boolean;
			time_taken: number;
			score: number;
		}>;
		selected_language?: string;
		translations?: { [lng: string]: Question };
		username_avatar_map: undefined | { [username: string]: string };
	}

	let {
		data = $bindable(),
		question,
		new_data,
		selected_language,
		translations,
		username_avatar_map
	}: Props = $props();

	// let data_by_username = {};

	const group_username_by_score = (new_d: any[]): { [username: string]: number } => {
		let ret_data: { [username: string]: number } = {};
		for (const i of new_data) {
			ret_data[i.username] = i.score;
		}
		return ret_data;
	};
	let score_by_username = $derived(group_username_by_score(new_data));

	let player_names = $derived(
		Object.keys(data).sort((a, b) => {
			const scoreA = parseFloat(data[a]) || 0;
			const scoreB = parseFloat(data[b]) || 0;
			return scoreB - scoreA;
		})
	);

	if (JSON.stringify(data) === '{}') {
		for (const i of new_data) {
			data[i.username] = 0;
		}
	}

	let show_new_score_clicked = $state(false);

	const show_new_score = () => {
		for (const i of player_names) {
			if (isNaN(data[i])) {
				data[i] = 0;
			}
			console.log(score_by_username[i], '1');
			data[i] = (score_by_username[i] ?? 0) + data[i];
		}
		for (const i of new_data) {
			if (!data[i.username]) {
				data[i.username] = score_by_username[i.username];
			}
		}
		show_new_score_clicked = true;
		setTimeout(() => {
			data = data;
		}, 800);
	};

	onMount(() => {
		setTimeout(show_new_score, 1000);
	});

	// https://svelte.dev/repl/96a58afdea2248a5b7e489160ffba887?version=3.44.2
</script>

<div class="h-full flex flex-col">
	<div class="flex justify-center">
		<div>
			<table class="table-auto text-xl">
				<thead>
					<tr>
						<th class="p-2 border-r border-r-black border-b-2 border-b-black"
							>{$t('words.player')}</th
						>
						<th class="p-2 border-b-2 border-b-black"
							>{$t('words.point', { count: 2 })}</th
						>
						{#if show_new_score_clicked}
							<th in:fly|global={{ x: 300 }} class="p-2 border-b-2 border-b-black"
								>{$t('play_page.points_added')}
							</th>
						{/if}
					</tr>
				</thead>
				<tbody>
					{#each player_names as player, i (player)}
						<tr animate:flip>
							<td class:hidden={i > 3} class="p-2 border-r border-r-black">
								<div class="flex items-center gap-3">
									{#if username_avatar_map?.[player]}
										<div
											class="w-20 h-20 shrink-0 rounded-full overflow-hidden
                                            [&_svg]:block [&_svg]:w-full [&_svg]:h-auto"
										>
											{@html render_avatar(
												id_string_to_data(username_avatar_map[player])
											)}
										</div>
									{/if}
									<span>{player}</span>
								</div>
							</td>
							<td class:hidden={i > 3} class="p-2">{data[player]}</td>
							{#if show_new_score_clicked}
								<td
									in:fly|global={{ x: 300 }}
									class:hidden={i > 3}
									class="p-2"
									class:text-red-600={score_by_username[player] === 0 ||
										score_by_username[player] === undefined}
								>
									+{score_by_username[player] ?? '0'}
								</td>
							{/if}
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	</div>
	{#if question.type === QuizQuestionType.ABCD || question.type === QuizQuestionType.VOTING || question.type === QuizQuestionType.TEXT}
		<div class="mt-12">
			<VotingResults data={new_data} {question} {selected_language} {translations} />
		</div>
	{/if}
</div>
