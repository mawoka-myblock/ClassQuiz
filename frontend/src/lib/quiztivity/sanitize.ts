// SPDX-FileCopyrightText: 2026 Marlon W (Mawoka)
//
// SPDX-License-Identifier: MPL-2.0

import DOMPurify from 'dompurify';
import { marked } from 'marked';

// Raw HTML in Markdown passes through marked, so only the elements Markdown itself produces are kept.
// A blocklist is not enough: with forms or the class attribute (the site's own CSS has full-window
// overlay classes), a shared page could cover the screen with a fake sign-in box.
const ALLOWED_TAGS = [
	'h1',
	'h2',
	'h3',
	'h4',
	'h5',
	'h6',
	'p',
	'br',
	'hr',
	'strong',
	'em',
	'b',
	'i',
	'del',
	's',
	'code',
	'pre',
	'blockquote',
	'ul',
	'ol',
	'li',
	'a',
	'img',
	'table',
	'thead',
	'tbody',
	'tr',
	'th',
	'td',
	'sup',
	'sub'
];
const ALLOWED_ATTR = ['href', 'src', 'alt', 'title', 'align', 'start'];

export const render_markdown = (markdown: string): string =>
	DOMPurify.sanitize(marked.parse(markdown) as string, {
		ALLOWED_TAGS,
		ALLOWED_ATTR,
		ALLOW_DATA_ATTR: false,
		ALLOW_ARIA_ATTR: false
	});
