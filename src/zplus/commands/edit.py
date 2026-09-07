"""edit: open a ZPLUS-managed Markdown source file in Sublime Text."""

import os
import subprocess
from urllib.parse import parse_qs, urlparse


def open_file(project_dir, relative_path):
    """Open a project-relative source file in Sublime Text."""
    project_dir = os.path.abspath(project_dir)
    path = os.path.abspath(os.path.join(project_dir, "docs", relative_path))

    # Never allow the browser URL to escape the project directory.
    if not (path == project_dir or path.startswith(project_dir + os.sep)):
        raise SystemExit("error: edit path escapes the project directory")

    if not os.path.isfile(path):
        raise SystemExit(f"error: source file not found: {path}")

    subprocess.Popen(["subl", path])
    print(f"✔ opened {os.path.relpath(path, project_dir)}")
    return 0


def handle_url(url):
    """Handle a zplus://edit URL.

    Project locations are resolved from ~/.config/zplus/projects.toml.
    """
    parsed = urlparse(url)

    if parsed.scheme != "zplus" or parsed.netloc != "edit":
        raise SystemExit("error: unsupported zplus URL")

    params = parse_qs(parsed.query)
    project = params.get("project", [None])[0]
    relative_path = params.get("path", [None])[0]

    if not project or not relative_path:
        raise SystemExit("error: zplus edit URL requires project and path")

    registry = os.path.expanduser("~/.config/zplus/projects.toml")

    if not os.path.exists(registry):
        raise SystemExit(
            f"error: ZPLUS project registry not found: {registry}"
        )

    import tomllib

    with open(registry, "rb") as f:
        data = tomllib.load(f)

    projects = data.get("project", {})
    project_dir = projects.get(project)

    if not project_dir:
        raise SystemExit(
            f"error: project '{project}' is not registered with ZPLUS"
        )

    return open_file(project_dir, relative_path)


def apply(project_dir):
    """Prepare the project for local ZPLUS browser editing."""
    project_dir = os.path.abspath(project_dir)

    # Ensure the project registry exists and contains this project.
    registry = os.path.expanduser("~/.config/zplus/projects.toml")
    os.makedirs(os.path.dirname(registry), exist_ok=True)

    import tomllib

    data = {"project": {}}

    if os.path.exists(registry):
        with open(registry, "rb") as f:
            data = tomllib.load(f)

    projects = data.setdefault("project", {})
    project_id = os.path.basename(project_dir)

    if projects.get(project_id) != project_dir:
        projects[project_id] = project_dir

        lines = ["[project]"]
        for name, path in sorted(projects.items()):
            escaped = path.replace("\\", "\\\\").replace('"', '\\"')
            lines.append(f'{name} = "{escaped}"')

        with open(registry, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    return 0
