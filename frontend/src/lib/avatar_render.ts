// SPDX-FileCopyrightText: 2026 Marlon W (Mawoka)
//
// SPDX-License-Identifier: MPL-2.0

// Written by GML-5.3 Flash instruced to write a renderer for the transformed templates

/**
 * Client-side avatar renderer.
 *
 * All Jinja processing happens ahead of time: frontend/scripts/
 * gen_avatar_templates.py renders the original templates (the same ones the
 * backend's py_avataaars_no_png uses, see classquiz/routers/avatar.py) with
 * placeholder colors and pre-resolved includes, and writes
 * avatar_templates.json. At runtime we only pick the snippet for the chosen
 * part of each slot, splice the snippets into the main skeleton and
 * substitute the color placeholders — no template engine involved.
 *
 * The index of an enum entry is the value the editor/API works with; the order
 * must match the enum member order in py_avataaars_no_png (that's what
 * AvatarItemsAsList in classquiz/routers/avatar.py uses for the same indexes).
 */

import raw_templates from './avatar_templates.json' with { type: 'json' };

export interface AvatarData {
	skin_color: number;
	top_type: number;
	hair_color: number;
	facial_hair_type: number;
	facial_hair_color: number;
	mouth_type: number;
	eyebrow_type: number;
	accessories_type: number;
	hat_color: number;
	clothe_type: number;
	clothe_color: number;
	clothe_graphic_type: number;
}

export type AvatarKey = keyof AvatarData;

export const get_urlparams = (d: AvatarData | Record<AvatarKey, number>): string => {
	return new URLSearchParams(d as unknown as Record<string, string>).toString();
};

interface EnumValue {
	name: string;
	main_value: string;
}

type TemplateMap = Record<string, string>;

const TEMPLATES = raw_templates as TemplateMap;

enum SKIN_COLORS {
	BLACK = '#614335',
	TANNED = '#FD9841',
	YELLOW = '#F8D25C',
	PALE = '#FFDBB4',
	LIGHT = '#EDB98A',
	BROWN = '#D08B5B',
	DARK_BROWN = '#AE5D29'
}
const HAIR_COLORS: EnumValue[] = [
	{ name: 'BLACK', main_value: '#2C1B18' },
	{ name: 'AUBURN', main_value: '#A55728' },
	{ name: 'BLONDE', main_value: '#B58143' },
	{ name: 'BLONDE_GOLDEN', main_value: '#D6B370' },
	{ name: 'BROWN', main_value: '#724133' },
	{ name: 'BROWN_DARK', main_value: '#4A312C' },
	{ name: 'PASTEL_PINK', main_value: '#F59797' },
	{ name: 'PLATINUM', main_value: '#ECDCBF' },
	{ name: 'RED', main_value: '#C93305' },
	{ name: 'SILVER_GRAY', main_value: '#E8E1E1' }
];
const COLORS: EnumValue[] = [
	{ name: 'BLACK', main_value: '#262E33' },
	{ name: 'BLUE_01', main_value: '#65C9FF' },
	{ name: 'BLUE_02', main_value: '#5199E4' },
	{ name: 'BLUE_03', main_value: '#25557C' },
	{ name: 'GRAY_01', main_value: '#E6E6E6' },
	{ name: 'GRAY_02', main_value: '#929598' },
	{ name: 'HEATHER', main_value: '#3C4F5C' },
	{ name: 'PASTEL_BLUE', main_value: '#B1E2FF' },
	{ name: 'PASTEL_GREEN', main_value: '#A7FFC4' },
	{ name: 'PASTEL_ORANGE', main_value: '#FFDEB5' },
	{ name: 'PASTEL_RED', main_value: '#FFAFB9' },
	{ name: 'PASTEL_YELLOW', main_value: '#FFFFB1' },
	{ name: 'PINK', main_value: '#FF488E' },
	{ name: 'RED', main_value: '#FF5C5C' },
	{ name: 'WHITE', main_value: '#FFFFFF' }
];
const TOP_TYPES = [
	'NO_HAIR',
	'EYE_PATCH',
	'HAT',
	'HIJAB',
	'TURBAN',
	'WINTER_HAT1',
	'WINTER_HAT2',
	'WINTER_HAT3',
	'WINTER_HAT4',
	'LONG_HAIR_BIG_HAIR',
	'LONG_HAIR_BOB',
	'LONG_HAIR_BUN',
	'LONG_HAIR_CURLY',
	'LONG_HAIR_CURVY',
	'LONG_HAIR_DREADS',
	'LONG_HAIR_FRIDA',
	'LONG_HAIR_FRO',
	'LONG_HAIR_FRO_BAND',
	'LONG_HAIR_NOT_TOO_LONG',
	'LONG_HAIR_MIA_WALLACE',
	'LONG_HAIR_SHAVED_SIDES',
	'LONG_HAIR_STRAIGHT',
	'LONG_HAIR_STRAIGHT2',
	'LONG_HAIR_STRAIGHT_STRAND',
	'SHORT_HAIR_DREADS_01',
	'SHORT_HAIR_DREADS_02',
	'SHORT_HAIR_FRIZZLE',
	'SHORT_HAIR_SHAGGY_MULLET',
	'SHORT_HAIR_SHORT_CURLY',
	'SHORT_HAIR_SHORT_FLAT',
	'SHORT_HAIR_SHORT_ROUND',
	'SHORT_HAIR_SHORT_WAVED',
	'SHORT_HAIR_SIDES',
	'SHORT_HAIR_THE_CAESAR',
	'SHORT_HAIR_THE_CAESAR_SIDE_PART'
];
const FACIAL_HAIR_TYPES = [
	'DEFAULT',
	'BEARD_MEDIUM',
	'BEARD_LIGHT',
	'BEARD_MAJESTIC',
	'MOUSTACHE_FANCY',
	'MOUSTACHE_MAGNUM'
];
const CLOTHE_TYPES = [
	'BLAZER_SHIRT',
	'BLAZER_SWEATER',
	'COLLAR_SWEATER',
	'GRAPHIC_SHIRT',
	'HOODIE',
	'OVERALL',
	'SHIRT_CREW_NECK',
	'SHIRT_SCOOP_NECK',
	'SHIRT_V_NECK'
];
const CLOTHE_GRAPHIC_TYPES = [
	'BAT',
	'CUMBIA',
	'DEER',
	'DIAMOND',
	'HOLA',
	'PIZZA',
	'RESIST',
	'SELENA',
	'BEAR',
	'SKULL_OUTLINE',
	'SKULL'
];
const MOUTH_TYPES = [
	'DEFAULT',
	'CONCERNED',
	'DISBELIEF',
	'EATING',
	'GRIMACE',
	'SAD',
	'SCREAM_OPEN',
	'SERIOUS',
	'SMILE',
	'TONGUE',
	'TWINKLE',
	'VOMIT'
];
const EYEBROW_TYPES = [
	'DEFAULT',
	'DEFAULT_NATURAL',
	'ANGRY',
	'ANGRY_NATURAL',
	'FLAT_NATURAL',
	'RAISED_EXCITED',
	'RAISED_EXCITED_NATURAL',
	'SAD_CONCERNED',
	'SAD_CONCERNED_NATURAL',
	'UNI_BROW_NATURAL',
	'UP_DOWN',
	'UP_DOWN_NATURAL',
	'FROWN_NATURAL'
];
const ACCESSORY_TYPES = [
	'DEFAULT',
	'KURT',
	'PRESCRIPTION_01',
	'PRESCRIPTION_02',
	'ROUND',
	'SUNGLASSES',
	'WAYFARERS'
];
// The frontend never edits eyes or the nose; the backend always uses DEFAULT too.
const EYE_TYPES = ['DEFAULT'];
const NOSE_TYPES = ['DEFAULT'];

function color_entry(list: EnumValue[], index: number, what: string): EnumValue {
	const value = list[index];
	if (value === undefined) {
		throw new Error(`Avatar ${what} index out of range: ${index}`);
	}
	return value;
}

function hex_entry(values: string[], index: number, what: string): string {
	const value = values[index];
	if (value === undefined) {
		throw new Error(`Avatar ${what} index out of range: ${index}`);
	}
	return value;
}

function type_entry(names: string[], index: number, what: string): EnumValue {
	const name = names[index];
	if (name === undefined) {
		throw new Error(`Avatar ${what} index out of range: ${index}`);
	}
	return { name, main_value: '' };
}

const SLOT_PATTERN = /<!--AVATAR_SLOT:([^:>]+):(\w+)(:ignore)?(:mask=[^>]+)?-->/g;

function slot_values(data: AvatarData): Record<string, { name: string }> {
	return {
		top_type: type_entry(TOP_TYPES, data.top_type, 'top_type'),
		facial_hair_type: type_entry(FACIAL_HAIR_TYPES, data.facial_hair_type, 'facial_hair_type'),
		accessories_type: type_entry(ACCESSORY_TYPES, data.accessories_type, 'accessories_type'),
		mouth_type: type_entry(MOUTH_TYPES, data.mouth_type, 'mouth_type'),
		eye_type: type_entry(EYE_TYPES, 0, 'eye_type'),
		nose_type: type_entry(NOSE_TYPES, 0, 'nose_type'),
		eyebrow_type: type_entry(EYEBROW_TYPES, data.eyebrow_type, 'eyebrow_type'),
		clothe_type: type_entry(CLOTHE_TYPES, data.clothe_type, 'clothe_type'),
		clothe_graphic_type: type_entry(
			CLOTHE_GRAPHIC_TYPES,
			data.clothe_graphic_type,
			'clothe_graphic_type'
		)
	};
}

function expand_slots(
	svg: string,
	values: Record<string, { name: string }>,
	templates: TemplateMap,
	depth: number
): string {
	if (depth > 5) {
		throw new Error('Avatar template nesting is too deep');
	}
	return svg.replace(
		SLOT_PATTERN,
		(_match, dir: string, var_name: string, optional: string, mask: string) => {
			const value = values[var_name];
			if (value === undefined) {
				throw new Error(`Unknown avatar slot variable: ${var_name}`);
			}
			const path = `${dir}/${value.name.toLowerCase()}.svg`;
			let snippet = templates[path];
			if (snippet === undefined) {
				if (optional === ':ignore') {
					return '';
				}
				throw new Error(`Avatar template not found: ${path}`);
			}
			// Snippets spliced under a {% with maskID=... %} include (the shirt
			// graphics) reference the includer's mask via the __MASK_ID__
			// placeholder, whose build-time value travels in the marker.
			if (mask !== undefined) {
				snippet = snippet.split('__MASK_ID__').join(mask.slice(':mask='.length));
			}
			// Spliced snippets can contain slots themselves (a top pulls in its
			// facial hair and accessories, the graphic shirt pulls in the graphic).
			return expand_slots(snippet, values, templates, depth + 1);
		}
	);
}

export function render_avatar(data: AvatarData): string {
	const map = TEMPLATES;
	const skeleton = map['main.svg'];
	if (skeleton === undefined) {
		throw new Error('Avatar skeleton main.svg is missing from the generated templates');
	}
	let svg = expand_slots(skeleton, slot_values(data), map, 0);
	const colors: Array<[string, string]> = [
		// A string enum's values are the hex colors, but the API value is the
		// declaration position — string enums have no reverse mapping, so the
		// index has to be resolved positionally.
		['__SKIN__', hex_entry(Object.values(SKIN_COLORS), data.skin_color, 'skin_color')],
		['__HAIR__', color_entry(HAIR_COLORS, data.hair_color, 'hair_color').main_value],
		[
			'__FACIAL_HAIR__',
			color_entry(HAIR_COLORS, data.facial_hair_color, 'facial_hair_color').main_value
		],
		['__HAT__', color_entry(COLORS, data.hat_color, 'hat_color').main_value],
		['__CLOTHE__', color_entry(COLORS, data.clothe_color, 'clothe_color').main_value]
	];
	for (const [placeholder, hex] of colors) {
		svg = svg.split(placeholder).join(hex);
	}
	return svg;
}

// must match code in python (at least of generator)
const AVATAR_FIELDS = [
	'skin_color',
	'top_type',
	'hair_color',
	'facial_hair_type',
	'facial_hair_color',
	'mouth_type',
	'eyebrow_type',
	'accessories_type',
	'hat_color',
	'clothe_type',
	'clothe_color',
	'clothe_graphic_type'
] as const;

export function id_string_to_data(data: string): AvatarData {
	const ids = data.split(',');
	if (ids.length !== AVATAR_FIELDS.length) {
		throw new Error(
			`Avatar data must consist of ${AVATAR_FIELDS.length} comma-separated values, got ${ids.length}`
		);
	}
	const d = {} as AvatarData;
	AVATAR_FIELDS.forEach((field, i) => {
		d[field] = Number(ids[i]);
	});
	return d;
}

export function data_to_id_string(data: AvatarData): string {
	return AVATAR_FIELDS.map((field) => data[field]).join(',');
}
