"""apply: idempotent overlay + update, profile-aware.

Materializes editable files only if absent (never clobbers content), generates a
unique salt, patches zensical.toml's nav region + .gitignore, and removes the
plaintext Actions auto-deploy. The project's `zplus.toml` is composed from the
chosen profile's ordered types (self-contained); re-runs reuse the recorded profile.
"""
import json
import os
import secrets
import sys
import re

from .. import manifest as manifest_mod, paths
from ..patch import gitignore, toml_nav
from . import nav


def _write_if_absent(target, data_bytes):
    if os.path.exists(target):
        return False
    os.makedirs(os.path.dirname(target) or ".", exist_ok=True)
    with open(target, "wb") as f:
        f.write(data_bytes)
    return True


def _effective_profile(project_dir, requested):
    """Explicit profile wins; otherwise reuse the project's recorded profile."""
    if requested:
        return requested

    zt = os.path.join(project_dir, "zplus.toml")
    if os.path.exists(zt):
        recorded = manifest_mod.load(zt).project.profile
        if recorded:
            return recorded

    return "projecthub"


def _ensure_manifest(project_dir, profile):
    """Synchronize the project manifest with the selected profile.

    Profile-managed types are authoritative: their definitions are refreshed
    from the current user type library and kept in profile order.

    Types not belonging to the profile are treated as project-local and are
    preserved verbatim after the profile-managed types.
    """
    target = os.path.join(project_dir, "zplus.toml")

    if profile not in manifest_mod.available_profiles():
        raise SystemExit(
            f"error: unknown profile '{profile}'. "
            f"Available: {', '.join(manifest_mod.available_profiles())}"
        )

    if not os.path.exists(target):
        with open(target, "w", encoding="utf-8") as f:
            f.write(manifest_mod.resolve_profile_text(profile))
        return "created"

    manifest = manifest_mod.load(target)
    profile_manifest = manifest_mod.resolve_profile(profile)

    text = open(target, encoding="utf-8").read()

    # An explicit --profile selection becomes the project's recorded profile.
    if manifest.project.profile != profile:
        updated = re.sub(
            r'(?m)^(\s*profile\s*=\s*)["\'][^"\']*["\']\s*$',
            rf'\1"{profile}"',
            text,
            count=1,
        )
        if updated == text:
            raise ValueError(
                "could not locate [project].profile in project manifest"
            )
        text = updated

    profile_names = [t.name for t in profile_manifest.types]
    existing_names = [t.name for t in manifest.types]

    # Locate existing [[type]] blocks so project-local types can be preserved.
    blocks = {}
    positions = []

    for name in existing_names:
        marker = f'[[type]]\nname = "{name}"'
        position = text.find(marker)

        if position == -1:
            raise ValueError(
                f"could not locate existing type '{name}' in project manifest"
            )

        positions.append((position, name))

    positions.sort()

    if positions:
        prefix = text[:positions[0][0]].rstrip()
    else:
        prefix = text.rstrip()

    for index, (position, name) in enumerate(positions):
        end = (
            positions[index + 1][0]
            if index + 1 < len(positions)
            else len(text)
        )
        blocks[name] = text[position:end].strip()

    # Profile-managed types come from the current library definition.
    refreshed = []
    added = []

    for name in profile_names:
        library_block = paths.read_type_fragment(name).strip()

        if name in blocks:
            if blocks[name] != library_block:
                refreshed.append(name)
        else:
            added.append(name)

        blocks[name] = library_block

    # Profile types first, in canonical profile order.
    ordered_names = list(profile_names)

    # Preserve project-local/unmanaged types after profile types.
    ordered_names.extend(
        name for name in existing_names
        if name not in profile_names
    )

    new_text = prefix + "\n\n" + "\n\n".join(
        blocks[name] for name in ordered_names
    ) + "\n"

    if new_text == text:
        return False

    with open(target, "w", encoding="utf-8") as f:
        f.write(new_text)

    return {
        "added": added,
        "refreshed": refreshed,
    }


def _materialize_templates(project_dir):
    """Copy each project type's library template into templates/ if absent."""
    m = manifest_mod.load(os.path.join(project_dir, "zplus.toml"))
    library = set(paths.list_types())
    dest = os.path.join(project_dir, "templates")
    os.makedirs(dest, exist_ok=True)
    written = []
    for t in m.types:
        if not t.templated:
            continue  # section types have no template
        if t.name not in library:
            continue  # a project-only type ships its own template
        if _write_if_absent(os.path.join(dest, t.template),
                            paths.read_type_template(t.name)):
            written.append(t.template)
    return written


def _materialize_landings(project_dir):
    """Write docs/<folder>/index.md from each type's `landing` text, if absent."""
    m = manifest_mod.load(os.path.join(project_dir, "zplus.toml"))
    written = []
    for t in m.types:
        landing = t.landing or f"Browse {t.label.lower()}."
        folder = os.path.join(project_dir, "docs", t.folder)
        os.makedirs(folder, exist_ok=True)
        idx = os.path.join(folder, "index.md")
        if not os.path.exists(idx):
            with open(idx, "w", encoding="utf-8") as f:
                f.write(f"# {t.label}\n\n{landing}\n")
            written.append(t.folder)
    return written


def _ensure_salt(project_dir):
    target = os.path.join(project_dir, ".staticrypt.json")
    if os.path.exists(target):
        return False
    with open(target, "w", encoding="utf-8") as f:
        json.dump({"salt": secrets.token_hex(16)}, f)
    return True


def _patch_file(target, transform):
    text = ""
    if os.path.exists(target):
        with open(target, encoding="utf-8") as f:
            text = f.read()
    new = transform(text)
    if new != text:
        with open(target, "w", encoding="utf-8") as f:
            f.write(new)
        return True
    return False

def apply(project_dir, profile=None):
    actions = []
    profile = _effective_profile(project_dir, profile)

    manifest_result = _ensure_manifest(project_dir, profile)

    if manifest_result == "created":
        actions.append(f"created zplus.toml from profile '{profile}'")
    elif manifest_result:
        added = manifest_result["added"]
        refreshed = manifest_result["refreshed"]

        details = []

        if added:
            details.append(f"added: {', '.join(added)}")

        if refreshed:
            details.append(f"refreshed: {', '.join(refreshed)}")

        actions.append(
            f"updated zplus.toml from profile '{profile}' "
            f"({'; '.join(details)})"
        )

    tw = _materialize_templates(project_dir)
    if tw:
        actions.append(f"materialized {len(tw)} template(s)")

    lw = _materialize_landings(project_dir)
    if lw:
        actions.append(f"created {len(lw)} section landing page(s)")

    if _write_if_absent(
        os.path.join(project_dir, ".env.example"),
        paths.read_data("env.example")
    ):
        actions.append("created .env.example")

    if _write_if_absent(
        os.path.join(project_dir, ".env"),
        paths.read_data("env.example")
    ):
        actions.append("created .env — set SITE_PASSWORD before building")

    if _ensure_salt(project_dir):
        actions.append("generated a unique .staticrypt.json salt")

    zt = os.path.join(project_dir, "zensical.toml")

    if os.path.exists(zt):
        m = manifest_mod.load(os.path.join(project_dir, "zplus.toml"))

        if _patch_file(
            zt,
            lambda t: toml_nav.ensure_nav_region(
                t, m.project.managed_nav
            )
        ):
            actions.append("added the managed nav region to zensical.toml")

        nav.regenerate(project_dir)
        actions.append("regenerated nav from the manifest")

    else:
        actions.append(
            "WARNING: no zensical.toml — run inside a Zensical project"
        )

    if _patch_file(
        os.path.join(project_dir, ".gitignore"),
        gitignore.ensure_block
    ):
        actions.append("updated .gitignore (managed block)")

    docs_yml = os.path.join(
        project_dir,
        ".github",
        "workflows",
        "docs.yml"
    )

    if os.path.exists(docs_yml):
        os.remove(docs_yml)
        actions.append(
            "removed .github/workflows/docs.yml "
            "(plaintext auto-deploy)"
        )

    return actions


def _profile_from_argv(argv):
    if "--profile" in argv:
        i = argv.index("--profile")
        if i + 1 < len(argv):
            return argv[i + 1]
    return None

def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    for a in apply(os.getcwd(), profile=_profile_from_argv(argv)):
        print(f"  • {a}")
    print("✔ zplus apply complete")
    return 0
