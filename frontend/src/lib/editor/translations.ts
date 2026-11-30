// SPDX-FileCopyrightText: 2026 Marlon W (Mawoka)
//
// SPDX-License-Identifier: MPL-2.0

import type { EditorData, Question } from '$lib/quiz_types';

export function seed_language(data: EditorData, language: string): void {
	if (language === data.default_language) {
		return; // no seeding needed for default language
	}
	if (data.translations == null || data.meta_translations == null) {
		data.translations = {};
		data.meta_translations = {};
	}
	data.translations[language] = JSON.parse(JSON.stringify(data.questions));
	data.meta_translations[language] = { title: data.title, description: data.description };
}

export function remove_language(data: EditorData, language: string): void {
	if (data.translations != null) {
		delete data.translations[language];
	}
	if (data.meta_translations != null) {
		delete data.meta_translations[language];
	}
}

export function is_untranslated(base: Question, variant: Question | undefined): boolean {
	if (variant === undefined) {
		return true;
	}
	if (variant.question.trim() === base.question.trim()) {
		return true;
	}
	if (Array.isArray(base.answers) && Array.isArray(variant.answers)) {
		const base_answers = base.answers as any[];
		const variant_answers = variant.answers as any[];
		return base_answers.some((base_answer, index) => {
			if (typeof base_answer?.answer !== 'string') {
				return false; // nothing translatable
			}
			const variant_answer = variant_answers[index];
			return (
				variant_answer === undefined ||
				!variant_answer.answer ||
				variant_answer.answer === base_answer.answer
			);
		});
	}
	return false;
}

export function question_needs_translation(
	base_questions: Question[],
	translations: Record<string, Question[]> | undefined,
	default_language: string | undefined,
	index: number
): boolean {
	if (!translations || !default_language) {
		return false;
	}
	const base = base_questions[index];
	if (base === undefined) {
		return false;
	}
	return Object.entries(translations).some(
		([language, variants]) =>
			language !== default_language && is_untranslated(base, variants[index])
	);
}

export function sync_translations(data: EditorData): void {
	if (!data.default_language || !data.translations || !data.meta_translations) {
		return;
	}
	if (data.translations[data.default_language] !== undefined) {
		// disallow default lng in translations
		delete data.translations[data.default_language];
	}
	if (data.meta_translations[data.default_language] !== undefined) {
		// disallow default lng in translations
		delete data.meta_translations[data.default_language];
	}
	for (const variants of Object.values(data.translations)) {
		while (variants.length > data.questions.length) {
			variants.pop();
		}
		for (let index = 0; index < data.questions.length; index++) {
			const base = data.questions[index];
			const variant = variants[index];
			if (variant === undefined) {
				variants.push(JSON.parse(JSON.stringify(base)));
				continue;
			}
			variant.type = base.type;
			variant.time = base.time;
			variant.image = base.image;
			variant.hide_results = base.hide_results;
			variant.score_multiplier = base.score_multiplier;
			if (!Array.isArray(base.answers) || !Array.isArray(variant.answers)) {
				variant.answers = JSON.parse(JSON.stringify(base.answers));
			} else {
				const base_answers = base.answers as any[];
				const variant_answers = variant.answers as any[];
				while (variant_answers.length > base_answers.length) {
					variant_answers.pop();
				}
				while (variant_answers.length < base_answers.length) {
					variant_answers.push(
						JSON.parse(JSON.stringify(base_answers[variant_answers.length]))
					);
				}
				for (let answer_index = 0; answer_index < base_answers.length; answer_index++) {
					const base_answer = base_answers[answer_index];
					const variant_answer = variant_answers[answer_index];
					for (const key of Object.keys(base_answer)) {
						if (key !== 'answer') {
							variant_answer[key] = base_answer[key];
						}
					}
					if (
						typeof variant_answer.answer !== 'string' &&
						typeof base_answer.answer === 'string'
					) {
						variant_answer.answer = base_answer.answer;
					}
				}
			}
		}
	}
}
