# SPDX-FileCopyrightText: 2026 Marlon W (Mawoka)
#
# SPDX-License-Identifier: MPL-2.0
# Script written by GLM 5.3-Flash instructed to create a script that transforms
# the python jina2 templates into a way fopr the frontend to read


import importlib.resources
import itertools
import json
import pathlib
import re

from jinja2 import Environment, PackageLoader, pass_context
from markupsafe import Markup

FRONTEND_DIR = pathlib.Path(__file__).resolve().parent.parent
TEMPLATES_PACKAGE = "py_avataaars_no_png"
OUTPUT_FILE = FRONTEND_DIR / "src" / "lib" / "avatar_templates.json"


SLOT_INCLUDE = re.compile(r"\{%-?\s*include\s+template_path\(\"([^\"]+)\",\s*(\w+)\)(\s+ignore\s+missing)?\s*-?%\}")

# A template_path include wrapped in {% with maskID=... %} (the graphics on the
# graphic shirt): the spliced snippet needs the includer's mask id, which only
# exists at build time — so the whole block becomes an avatar_slot() call that
# bakes the resolved mask id into the marker.
WITH_SLOT_INCLUDE = re.compile(
    r"\{%-?\s*with\s+maskID=(\w+)\s*-?%\}"
    r"\s*"
    r"\{%-?\s*include\s+template_path\(\"([^\"]+)\",\s*(\w+)\)(\s+ignore\s+missing)?\s*-?%\}"
    r"\s*"
    r"\{%-?\s*endwith\s*-?%\}"
)


@pass_context
def avatar_slot(context, directory: str, enum_var: str, ignore_missing: bool, mask_id: str) -> str:
    marker = f"<!--AVATAR_SLOT:{directory}:{enum_var}"
    if ignore_missing:
        marker += ":ignore"
    if mask_id:
        marker += f":mask={mask_id}"
    return Markup(marker + "-->")


unique_id_counter = itertools.count()


def unique_id(prefix: str) -> str:
    return f"py-avataaars-{prefix}-{next(unique_id_counter)}"


def template_name(context) -> str:
    runtime_context = getattr(context, "_TemplateReference__context", None) if context else None
    name = runtime_context.name if runtime_context else "unknown"
    name = name.replace(".svg", "").replace("/", "-").replace("\\", "-").replace("_", "-")
    return f"py-avataaars-{name}"


def template_path(path: str, enum_type) -> str:
    return f"{path}/{enum_type.name.lower()}.svg"


class ColorPlaceholder:
    name = "color"

    def __init__(self, placeholder: str):
        self.main_value = placeholder

    def __str__(self) -> str:
        return self.name


def render_context() -> dict:
    return {
        "unique_id": unique_id,
        "template_name": template_name,
        "template_path": template_path,
        "style": {"name": "TRANSPARENT"},
        "background_color": ColorPlaceholder("__BG__"),
        "skin_color": ColorPlaceholder("__SKIN__"),
        "hair_color": ColorPlaceholder("__HAIR__"),
        "facial_hair_color": ColorPlaceholder("__FACIAL_HAIR__"),
        "hat_color": ColorPlaceholder("__HAT__"),
        "clothe_color": ColorPlaceholder("__CLOTHE__"),
        "avatar_slot": avatar_slot,
        "maskID": "__MASK_ID__",
    }


class SlotPreprocessingLoader(PackageLoader):
    """Preprocesses every template the environment loads, so includes are also
    turned into slots when a template is pulled in by another template."""

    def get_source(self, environment, template):
        source, filename, uptodate = super().get_source(environment, template)
        source = WITH_SLOT_INCLUDE.sub(self._make_with_slot, source)
        return SLOT_INCLUDE.sub(self._make_slot, source), filename, uptodate

    @staticmethod
    def _make_slot(match: re.Match) -> str:
        ignore = ":ignore" if match.group(3) else ""
        return f"<!--AVATAR_SLOT:{match.group(1)}:{match.group(2)}{ignore}-->"

    @staticmethod
    def _make_with_slot(match: re.Match) -> str:
        ignore = "true" if match.group(4) else "false"
        return f'{{{{ avatar_slot("{match.group(2)}", "{match.group(3)}", ' f"{ignore}, {match.group(1)}) }}}}"


def minify(svg: str) -> str:
    svg = re.sub(r"\n", "", svg)
    svg = re.sub(r"(>)(\s+)(<)", r"\1\3", svg)
    svg = re.sub(r"\s+", r" ", svg)
    svg = re.sub(r'(")(\s+)(/>)', r"\1\3", svg)
    return svg


def main() -> None:
    environment = Environment(
        loader=SlotPreprocessingLoader(TEMPLATES_PACKAGE, "templates"),
        trim_blocks=True,
        lstrip_blocks=True,
        autoescape=True,
    )
    package_templates = importlib.resources.files(TEMPLATES_PACKAGE) / "templates"
    templates = {}
    for path in sorted(package_templates.rglob("*.svg")):
        relative = path.relative_to(package_templates).as_posix()
        templates[relative] = minify(environment.get_template(relative).render(**render_context()))
    OUTPUT_FILE.write_text(json.dumps(templates, ensure_ascii=False, sort_keys=True))
    print(f"Wrote {len(templates)} templates ({OUTPUT_FILE.stat().st_size} bytes) to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
