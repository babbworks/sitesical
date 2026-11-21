"""Profile inspection and management commands."""

import os
import re

from .. import manifest as manifest_mod
from .. import paths






def list_profiles():
    """List available profiles and their type counts."""

    for profile_name in paths.list_profiles():
        manifest = manifest_mod.resolve_profile(profile_name)
        count = len(manifest.types)

        print(f"{profile_name:<20} {count} types")

    return 0



def show(profile_name=None, project_dir=None):
    """Show the ordered types in a profile."""

    project_dir = project_dir or os.getcwd()

    if profile_name is None:
        site_profile, _ = _site_types(project_dir)

        if not site_profile:
            raise SystemExit(
                "error: no profile specified and current site has no recorded profile"
            )

        profile_name = site_profile

    if profile_name not in paths.list_profiles():
        raise SystemExit(
            f"error: unknown profile '{profile_name}'. "
            f"Available: {', '.join(paths.list_profiles())}"
        )

    manifest = manifest_mod.resolve_profile(profile_name)

    print(f"Profile: {profile_name}")
    print()
    print(f"Types ({len(manifest.types)}):")

    for index, type_def in enumerate(manifest.types, 1):
        print(f"  {index:>2}. {type_def.name}")

    return 0

def add_type(profile_name, type_name):
    if profile_name not in paths.list_profiles():
        raise SystemExit(
            f"error: unknown profile '{profile_name}'. "
            f"Available: {', '.join(paths.list_profiles())}"
        )

    if type_name not in paths.list_types():
        raise SystemExit(
            f"error: unknown type '{type_name}'. "
            f"Available: {', '.join(paths.list_types())}"
        )

    path = os.path.expanduser(
        f"~/.config/zplus/profiles/{profile_name}.toml"
    )

    with open(path, encoding="utf-8") as f:
        text = f.read()

    match = re.search(
        r'(?ms)^types\s*=\s*\[(.*?)\]',
        text,
    )

    if not match:
        raise SystemExit(
            f"error: profile '{profile_name}' has no types list"
        )

    body = match.group(1)

    if re.search(
        rf'(?m)^\s*["\']{re.escape(type_name)}["\']\s*,?\s*$',
        body,
    ) or re.search(
        rf'["\']{re.escape(type_name)}["\']',
        body,
    ):
        print(
            f"'{type_name}' is already in profile '{profile_name}'"
        )
        return False

    new_body = body.rstrip()

    if new_body and not new_body.endswith(","):
        new_body += ","

    new_body += f'\n    "{type_name}"'

    updated = text[:match.start(1)] + new_body + text[match.end(1):]

    with open(path, "w", encoding="utf-8") as f:
        f.write(updated)

    print(f"✔ added '{type_name}' to profile '{profile_name}'")
    return True




def remove_type(profile_name, type_name):
    """Remove a type from a profile."""

    if profile_name not in paths.list_profiles():
        raise SystemExit(
            f"error: unknown profile '{profile_name}'. "
            f"Available: {', '.join(paths.list_profiles())}"
        )

    path = os.path.expanduser(
        f"~/.config/zplus/profiles/{profile_name}.toml"
    )

    with open(path, encoding="utf-8") as f:
        text = f.read()

    match = re.search(
        r'(?ms)^types\s*=\s*\[(.*?)\]',
        text,
    )

    if not match:
        raise SystemExit(
            f"error: profile '{profile_name}' has no types list"
        )

    body = match.group(1)

    pattern = rf'(?m)^\s*["\']{re.escape(type_name)}["\']\s*,?\s*$'
    updated_body, count = re.subn(pattern, "", body)

    if count == 0:
        print(
            f"'{type_name}' is not in profile '{profile_name}'"
        )
        return False

    updated = text[:match.start(1)] + updated_body + text[match.end(1):]

    with open(path, "w", encoding="utf-8") as f:
        f.write(updated)

    print(f"✔ removed '{type_name}' from profile '{profile_name}'")
    return True

def _profile_types(profile_name):
    manifest = manifest_mod.resolve_profile(profile_name)
    return [t.name for t in manifest.types]


def _site_types(project_dir):
    path = os.path.join(project_dir, "zplus.toml")

    if not os.path.exists(path):
        return None, None

    manifest = manifest_mod.load(path)
    return manifest.project.profile, [t.name for t in manifest.types]








def rename(old_name, new_name):
    """Rename a profile in the user profile library."""

    profiles = paths.list_profiles()

    if old_name not in profiles:
        raise SystemExit(
            f"error: unknown profile '{old_name}'. "
            f"Available: {', '.join(profiles)}"
        )

    if new_name in profiles:
        raise SystemExit(
            f"error: profile '{new_name}' already exists"
        )

    if not new_name or "/" in new_name or "\\" in new_name:
        raise SystemExit(
            f"error: invalid profile name '{new_name}'"
        )

    old_path = os.path.expanduser(
        f"~/.config/zplus/profiles/{old_name}.toml"
    )
    new_path = os.path.expanduser(
        f"~/.config/zplus/profiles/{new_name}.toml"
    )

    if not os.path.exists(old_path):
        raise SystemExit(
            f"error: profile '{old_name}' has no user-library definition"
        )

    os.rename(old_path, new_path)

    print(f"✔ renamed profile '{old_name}' to '{new_name}'")
    return 0

def diff(profile_name=None, project_dir=None):
    """Show differences between a profile and the current site."""

    project_dir = project_dir or os.getcwd()

    if profile_name is None:
        site_profile, site_types = _site_types(project_dir)

        if not site_profile:
            raise SystemExit(
                "error: no profile specified and current site has no recorded profile"
            )

        profile_name = site_profile
    else:
        _, site_types = _site_types(project_dir)

    if profile_name not in paths.list_profiles():
        raise SystemExit(
            f"error: unknown profile '{profile_name}'. "
            f"Available: {', '.join(paths.list_profiles())}"
        )

    profile_types = _profile_types(profile_name)

    print(f"Profile: {profile_name}")

    if site_types is None:
        print("Site: no zplus.toml")
        print()
        print("All profile types are missing from the site.")
        return 1

    profile_set = set(profile_types)
    site_set = set(site_types)

    missing = [
        name for name in profile_types
        if name not in site_set
    ]

    local = [
        name for name in site_types
        if name not in profile_set
    ]

    common_profile_order = [
        name for name in profile_types
        if name in site_set
    ]

    common_site_order = [
        name for name in site_types
        if name in profile_set
    ]

    order_drift = common_profile_order != common_site_order

    changed = False

    if missing:
        changed = True
        print()
        print("MISSING FROM SITE")
        for name in missing:
            print(f"  {name}")

    if local:
        changed = True
        print()
        print("SITE-LOCAL")
        for name in local:
            print(f"  {name}")

    if order_drift:
        changed = True
        print()
        print("ORDER DIFFERENCE")
        print("  Profile:")
        print("    " + " → ".join(profile_types))
        print("  Site:")
        print("    " + " → ".join(site_types))

    if not changed:
        print()
        print("Profile and site are synchronized.")

    return 1 if changed else 0

def check(profile_name=None, project_dir=None):
    """Compare the type library, a profile, and optionally the current site."""

    project_dir = project_dir or os.getcwd()

    profiles = paths.list_profiles()

    if profile_name is None:
        site_profile, site_types = _site_types(project_dir)

        if site_profile:
            profile_name = site_profile
        else:
            raise SystemExit(
                "error: no profile specified and current site has no recorded profile"
            )
    else:
        site_profile, site_types = _site_types(project_dir)

    if profile_name not in profiles:
        raise SystemExit(
            f"error: unknown profile '{profile_name}'. "
            f"Available: {', '.join(profiles)}"
        )

    library_types = paths.list_types()
    profile_types = _profile_types(profile_name)

    library_set = set(library_types)
    profile_set = set(profile_types)

    missing_from_profile = [
        name for name in library_types
        if name not in profile_set
    ]

    missing_from_library = [
        name for name in profile_types
        if name not in library_set
    ]

    print(f"Profile: {profile_name}")

    if site_profile:
        print(f"Site profile: {site_profile}")

    print()
    print(f"Type library: {len(library_types)}")
    print(f"Profile types: {len(profile_types)}")

    print()
    print("LIBRARY → PROFILE")

    if missing_from_profile:
        print("  Not in profile:")
        for name in missing_from_profile:
            print(f"    {name}")
    else:
        print("  All library types are in the profile.")

    if missing_from_library:
        print()
        print("PROFILE → LIBRARY")
        print("  Missing from type library:")
        for name in missing_from_library:
            print(f"    {name}")

    if site_types is not None:
        site_set = set(site_types)

        missing_from_site = [
            name for name in profile_types
            if name not in site_set
        ]

        site_local = [
            name for name in site_types
            if name not in profile_set
        ]

        print()
        print("PROFILE → SITE")

        if missing_from_site:
            print("  Missing from site:")
            for name in missing_from_site:
                print(f"    {name}")
        else:
            print("  All profile types are present in the site.")

        print()
        print("SITE → PROFILE")

        if site_local:
            print("  Site-local:")
            for name in site_local:
                print(f"    {name}")
        else:
            print("  No site-local types.")

    return 0
