// SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
//
// SPDX-License-Identifier: MPL-2.0

import { error } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';
import { is_id } from '$lib/ids';

export const load: PageServerLoad = async ({ params, parent, request }) => {
	const { quiz_id } = params;
	if (!is_id(quiz_id)) {
		error(404);
	}
	// Send the visitor's login along, so that owners can still open their own private quizzes.
	const cookie = request.headers.get('cookie');
	const res = await fetch(`${process.env.API_URL}/api/v1/quiz/get/public/${quiz_id}`, {
		headers: cookie ? { cookie } : {}
	});
	const { email } = await parent();
	if (res.status === 404 || res.status === 400) {
		error(404);
	} else if (res.status === 200) {
		const quiz = await res.json();
		return {
			quiz,
			logged_in: Boolean(email)
		};
	} else {
		error(500);
	}
};
