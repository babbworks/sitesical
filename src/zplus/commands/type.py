"""Commands for inspecting and editing the Zplus type library."""

import os

from .. import authoring, core, manifest, paths


_SHAPES = ("prose", "list", "task", "diagram")

_FIELD_TYPES = (
    "text",
    "enum",
    "multi-enum",
    "date",
    "number",
    "bool",
    "owner",
    "status",
    "ref",
)

_ORDERS = ("", "alpha", "date-desc")


def _ask(prompt, default=None):
    while True:
        value = input(prompt).strip()

        if value:
            return value

        if default is not None:
            return default

        print("  (required)")


def _yesno(prompt, default=True):
    suffix = "[Y/n]" if default else "[y/N]"
    value = input(f"{prompt} {suffix}  > ").strip().lower()

    if not value:
        return default

    return value[0] == "y"


def _choose(prompt, values, default=None):
    print(prompt)

    for index, value in enumerate(values, 1):
        marker = " (current)" if value == default else ""
        display = value if value else "(none)"
        print(f"  [{index}] {display}{marker}")

    while True:
        raw = input("  > ").strip()

        if not raw and default is not None:
            return default

        if raw.isdigit():
            index = int(raw)
            if 1 <= index <= len(values):
                return values[index - 1]

        if raw in values:
            return raw

        print(f"  pick 1–{len(values)} or a listed value")


def _collect_values(existing=None):
    existing = list(existing or [])

    if existing:
        print("  Current values:")
        for value in existing:
            print(f"    - {value}")

        if not _yesno("  Replace these values?", False):
            return existing

    values = []

    print("  Values — blank to finish:")

    while True:
        value = input("    > ").strip()

        if not value:
            break

        values.append(value)

    return values


def _collect_fields(existing=None):
    """Interactively edit a field list, using existing fields as defaults."""

    fields = list(existing or [])

    if fields:
        print("\nCurrent fields:")

        for index, field in enumerate(fields, 1):
            print(f"  [{index}] {field.name} ({field.type})")

        print()
        if not _yesno("Replace/edit the field list?", False):
            return fields

    fields = []

    print("\nFields — blank field name to finish.")

    while True:
        name = core.slugify(input("\n  Field name  > ").strip())

        if not name:
            break

        field_type = _choose(
            "  Field type:",
            _FIELD_TYPES,
            default="text",
        )

        required = _yesno("  Required?", False)

        values = []
        ref = ""
        many = False
        done = []

        if field_type in ("enum", "multi-enum", "status"):
            values = _collect_values()

        if field_type == "status" and values:
            print("  Done values — enter numbers separated by commas.")

            for index, value in enumerate(values, 1):
                print(f"    [{index}] {value}")

            raw = input("  > ").strip()

            if raw:
                for part in raw.split(","):
                    part = part.strip()

                    if part.isdigit():
                        index = int(part)
                        if 1 <= index <= len(values):
                            done.append(values[index - 1])

        if field_type == "ref":
            ref = _ask("  Reference type  > ")
            many = _yesno("  Multiple references?", False)

        if field_type == "multi-enum":
            many = True

        fields.append(manifest.Field(
            name=name,
            type=field_type,
            required=required,
            values=values,
            ref=ref,
            many=many,
            done=done,
        ))

    return fields


def _collect_sections(existing=None):
    """Interactively edit sections, using existing sections as defaults."""

    sections = list(existing or [])

    if sections:
        print("\nCurrent sections:")

        for index, section in enumerate(sections, 1):
            print(f"  [{index}] {section.heading} ({section.shape})")

        print()
        if not _yesno("Replace/edit the section list?", False):
            return sections

    sections = []

    print("\nSections — blank heading to finish.")

    while True:
        heading = input("  Section heading  > ").strip()

        if not heading:
            break

        shape = _choose(
            "  Shape:",
            _SHAPES,
            default="prose",
        )

        prompt = input("  Prompt (optional)  > ").strip()

        sections.append(
            authoring.section(heading, shape, prompt)
        )

    return sections


def _collect_landing(existing=""):
    print(
        "\nLanding/intro text — enter '.' on a line by itself to finish."
    )

    if existing:
        print("\nCurrent landing text:")
        print(existing)
        print()

        if not _yesno("Keep current landing text?", True):
            existing = ""

    if existing:
        return existing

    print("Enter replacement landing text:")
    lines = []

    while True:
        line = input()

        if line.strip() == ".":
            break

        lines.append(line)

    return "\n".join(lines).strip("\n")


def _user_type_path(name):
    return os.path.join(
        paths.user_type_dir(name),
        "type.toml",
    )


def list_types():
    """List available types."""

    for name in paths.list_types():
        print(name)

    return 0


def show(type_name):
    """Show a type definition."""

    if type_name not in paths.list_types():
        raise SystemExit(
            f"error: unknown type '{type_name}'. "
            f"Available: {', '.join(paths.list_types())}"
        )

    fragment = paths.read_type_fragment(type_name)
    parsed = manifest.loads(fragment, source=type_name)

    if not parsed.types:
        raise SystemExit(
            f"error: type '{type_name}' contains no type definition"
        )

    t = parsed.types[0]

    print(f"Type: {t.name}")
    print(f"Label: {t.label}")
    print(f"Folder: {t.folder}")
    print(f"Templated: {t.templated}")
    print(f"Landing: {t.landing}")

    if t.template:
        print(f"Template: {t.template}")

    if t.order:
        print(f"Order: {t.order}")

    if t.facet:
        print(f"Facet: {t.facet}")

    if t.sections:
        print("Sections:")
        for section in t.sections:
            print(f"  - {section.heading} [{section.shape}]")

    if t.fields:
        print("Fields:")
        for field in t.fields:
            details = [field.type]

            if field.required:
                details.append("required")

            if field.many:
                details.append("many")

            print(f"  - {field.name} ({', '.join(details)})")

    return 0


def remove(type_name):
    """Remove a type from the user type library."""

    if type_name not in paths.list_types():
        raise SystemExit(
            f"error: unknown type '{type_name}'. "
            f"Available: {', '.join(paths.list_types())}"
        )

    user_dir = paths.user_type_dir(type_name)

    if not os.path.isdir(user_dir):
        raise SystemExit(
            f"error: type '{type_name}' is bundled and has no user-library "
            "definition to remove"
        )

    answer = input(
        f"Remove user type '{type_name}' from the type library? [y/N]  > "
    ).strip().lower()

    if answer not in ("y", "yes"):
        print("Cancelled.")
        return 0

    shutil.rmtree(user_dir)

    print(f"✔ removed user type '{type_name}'")
    return 0

def edit(type_name):
    """Interactively edit a type in the user library."""

    if type_name not in paths.list_types():
        raise SystemExit(
            f"error: unknown type '{type_name}'. "
            f"Available: {', '.join(paths.list_types())}"
        )

    fragment = paths.read_type_fragment(type_name)
    parsed = manifest.loads(fragment, source=type_name)

    if not parsed.types:
        raise SystemExit(
            f"error: type '{type_name}' contains no type definition"
        )

    current = parsed.types[0]
    user_path = _user_type_path(type_name)
    user_exists = os.path.exists(user_path)

    print(f"zplus type edit — {type_name}\n")

    if not user_exists:
        print(
            "This type comes from the bundled library. "
            "Saving will create a user-library override."
        )

    label = _ask(
        f"Nav label [{current.label}]  > ",
        default=current.label,
    )

    folder = _ask(
        f"Docs folder [{current.folder}]  > ",
        default=current.folder,
    )

    templated = _yesno(
        "Templated?",
        current.templated,
    )

    sections = []
    if templated:
        sections = _collect_sections(current.sections)

    fields = _collect_fields(current.fields)

    landing = _collect_landing(current.landing)

    template = current.template
    if templated and not template:
        template = f"{type_name}.md"

    order = _choose(
        "Collection order:",
        _ORDERS,
        default=current.order,
    )

    facet = _ask(
        f"Facet field [{current.facet or 'none'}]  > ",
        default=current.facet,
    )

    # Preserve an existing customized template verbatim.
    template_bytes = None

    if templated:
        if user_exists:
            existing_template = os.path.join(
                paths.user_type_dir(type_name),
                "template.md",
            )

            if os.path.exists(existing_template):
                with open(existing_template, "rb") as f:
                    template_bytes = f.read()
        else:
            try:
                template_bytes = paths.read_type_template(type_name)
            except FileNotFoundError:
                template_bytes = None

    d = authoring.write_type(
        type_name,
        label,
        folder,
        sections,
        fields=fields,
        template=template,
        templated=templated,
        landing=landing,
        order=order,
        facet=facet,
    )

    if templated and template_bytes is not None:
        with open(os.path.join(d, "template.md"), "wb") as f:
            f.write(template_bytes)

    print(f"\n✔ edited type '{type_name}' → {d}")

    if not user_exists:
        print("  Created a user-library override of the bundled type.")

    return 0
