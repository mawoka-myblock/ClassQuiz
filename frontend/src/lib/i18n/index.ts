// SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
//
// SPDX-License-Identifier: MPL-2.0

import { I18nService } from './i18n-service';
import { I18NextTranslationService } from './translation-service';
import type { TType } from './translation-service';
import type { Readable, Writable } from 'svelte/store';
import { getContext, setContext } from 'svelte';

export type I18nContext = {
	t: Readable<TType>;
	currentLanguage: Writable<string>;
};
const CONTEXT_KEY = 't';
export const setLocalization = (context: I18nContext) => {
	return setContext<I18nContext>(CONTEXT_KEY, context);
};

// To make retrieving the t function easier.
export const getLocalization = () => {
	return getContext<I18nContext>(CONTEXT_KEY);
};

export const initLocalizationContext = (start_language: string): { i18n: I18nService } => {
	// Initialize our services
	const i18n = new I18nService();
	const translator = new I18NextTranslationService(i18n);
	let locale: any;
	if (start_language) {
		locale = start_language;
	}
	translator.locale.set(locale);
	// skipcq: JS-0357
	setLocalization({
		t: translator.translate,
		currentLanguage: locale
	});

	return {
		i18n
	};
};
