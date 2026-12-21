<!--
SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)

SPDX-License-Identifier: MPL-2.0
-->

<script lang="ts">
	import type { ABCDQuestion, VotingQuestion, TextQuestion, Question } from '$lib/quiz_types';
	import { QuizQuestionType } from '$lib/quiz_types';

	interface Props {
		data: any;
		question: ABCDQuestion | VotingQuestion | TextQuestion;
		selected_language?: string;
		translations?: { [lng: string]: Question };
	}

	let { data, question, selected_language, translations }: Props = $props();

	let quiz_answers = [];
	let quiz_colors: (string | undefined)[] = [];
	let answer_correct: boolean[] = $state([]);

	for (const i of question.answers) {
		quiz_answers.push(i.answer);
		quiz_colors.push('color' in i ? i.color : undefined);
		if ('right' in i) {
			answer_correct.push(i.right);
		}
	}

	let sorted_data: { [answer: string]: number } = $state({});
	for (const i of quiz_answers) {
		sorted_data[i] = 0;
	}
	for (const i of data) {
		sorted_data[i.answer] += 1;
	}

	$inspect(translations, selected_language);
</script>

<div class="flex justify-center w-full">
	<div
		class="m-auto w-fit gap-4 flex flex-col"
		style="grid-template-columns: repeat({quiz_answers.length}, minmax(0, 1fr));"
	>
		<div class="flex gap-12">
			{#each quiz_answers as answer}
				<span class="text-center self-end mx-auto text-lg"
					>{#if sorted_data[answer] > 0}{sorted_data[answer]}{/if}</span
				>
			{/each}
		</div>
		<div class="flex gap-12">
			{#each quiz_answers as answer, i}
				<div
					class="w-20 self-end flex justify-center border border-black shadow-xl rounded-sm"
					class:shadow-blue-500={answer_correct[i] &&
						question.type !== QuizQuestionType.VOTING}
					class:shadow-yellow-500={!answer_correct[i] &&
						question.type !== QuizQuestionType.VOTING}
					class:opacity-70={!answer_correct[i] &&
						question.type !== QuizQuestionType.VOTING}
					style="height: {(sorted_data[answer] * 20) /
						data.length}rem; background-color: {quiz_colors[i]
						? quiz_colors[i]
						: 'black'}"
				></div>
			{/each}
		</div>
		<div class="flex gap-12">
			{#each quiz_answers as answer, i}
				<div class="w-20">
					<p
						class="-rotate-45 text-xl text-str"
						class:line-through={!answer_correct[i] &&
							question.type !== QuizQuestionType.VOTING}
					>
						{translations?.[selected_language ?? 'unknown']?.answers[i].answer ??
							answer}
					</p>
				</div>
			{/each}
		</div>
	</div>
</div>
