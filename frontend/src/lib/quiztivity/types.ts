// SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
//
// SPDX-License-Identifier: MPL-2.0

export enum QuizTivityTypes {
	// eslint-disable-next-line no-unused-vars
	PDF = 'PDF',
	// eslint-disable-next-line no-unused-vars
	MEMORY = 'MEMORY',
	// eslint-disable-next-line no-unused-vars
	MARKDOWN = 'MARKDOWN',
	// eslint-disable-next-line no-unused-vars
	ABCD = 'ABCD'
}

export interface Pdf {
	url: string;
}

export interface MemoryCard {
	image?: string;
	text?: string;
	id: string;
}

export interface Memory {
	cards: MemoryCard[][];
}

export interface Markdown {
	markdown: string;
}

export interface AbcdAnswer {
	answer: string;
	correct: boolean;
}

export interface Abcd {
	question: string;
	answers: AbcdAnswer[];
}

interface BaseQuiztivityPage {
	title?: string;
	id?: string;
}

interface PdfPage extends BaseQuiztivityPage {
	type: QuizTivityTypes.PDF;
	data: Pdf;
}

interface MemoryPage extends BaseQuiztivityPage {
	type: QuizTivityTypes.MEMORY;
	data: Memory;
}

interface MarkdownPage extends BaseQuiztivityPage {
	type: QuizTivityTypes.MARKDOWN;
	data: Markdown;
}

interface AbcdPage extends BaseQuiztivityPage {
	type: QuizTivityTypes.ABCD;
	data: Abcd;
}

export type QuizTivityPage = PdfPage | MemoryPage | MarkdownPage | AbcdPage;

export interface Data {
	id?: string;
	title: string;
	pages: QuizTivityPage[];
}
