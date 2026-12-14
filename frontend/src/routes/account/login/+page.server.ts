// SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
//
// SPDX-License-Identifier: MPL-2.0

import { redirect } from '@sveltejs/kit';

// Only follow return paths that stay on this site, everything else goes to the dashboard
function safe_return_path(return_to: string | null, origin: string): string {
	if (!return_to || !return_to.startsWith('/')) {
		return '/dashboard';
	}
	let target: URL;
	try {
		target = new URL(return_to, origin);
	} catch {
		return '/dashboard';
	}
	if (target.origin !== origin) {
		return '/dashboard';
	}
	const path = target.pathname + target.search + target.hash;
	// "//host" would be read as a link to another site
	if (path.startsWith('//')) {
		return '/dashboard';
	}
	return path;
}

export async function load({ parent, url }) {
	const verified = url.searchParams.get('verified');
	const returnTo = safe_return_path(url.searchParams.get('returnTo'), url.origin);

	const { email } = await parent();
	if (email) {
		redirect(302, returnTo);
	}
	return {
		verified: verified !== null
	};
}
