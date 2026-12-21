// SPDX-FileCopyrightText: 2023 Marlon W (Mawoka)
//
// SPDX-License-Identifier: MPL-2.0

import { redirect } from '@sveltejs/kit';

// Only follow return paths that stay on this site, everything else goes to the dashboard.
// Paths without a leading slash and full links to this site are resolved against the site's origin.
function safe_return_path(return_to: string | null, origin: string): string {
	if (!return_to) {
		return '/dashboard';
	}
	let target: URL;
	try {
		target = new URL(return_to, origin);
	} catch {
		return '/dashboard';
	}
	// blob: URLs report the origin of the URL inside them, so the scheme has to match as well
	if (target.origin !== origin || target.protocol !== new URL(origin).protocol) {
		return '/dashboard';
	}
	const path = target.pathname + target.search + target.hash;
	// Only a path is returned; "//host" would be read as a link to another site
	if (!path.startsWith('/') || path.startsWith('//')) {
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
