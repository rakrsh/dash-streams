"""Build Mike-style versioned documentation layouts for GitHub Pages."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
VERSIONED = ROOT / "site"
PUBLISH = ROOT / "docs" / "_build" / "gh-pages"


def run(*args: str) -> None:
    subprocess.run(args, cwd=ROOT, check=True)


def copy_tree(source: Path, destination: Path) -> None:
    if not source.is_dir():
        return
    destination.mkdir(parents=True, exist_ok=True)
    for item in source.iterdir():
        target = destination / item.name
        if item.is_dir():
            shutil.copytree(item, target, dirs_exist_ok=True)
        else:
            shutil.copy2(item, target)


def fetch_existing_versions() -> list[dict[str, object]]:
    try:
        subprocess.run(
            ["git", "fetch", "origin", "gh-pages"],
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
        result = subprocess.run(
            ["git", "show", "FETCH_HEAD:versions.json"],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        value = json.loads(result.stdout)
        if isinstance(value, list):
            return value
    except (subprocess.CalledProcessError, json.JSONDecodeError, FileNotFoundError):
        pass
    return []


def merge_version_entry(
    versions: list[dict[str, object]],
    version: str,
    aliases: list[str],
) -> list[dict[str, object]]:
    remaining = [entry for entry in versions if entry.get("version") != version]
    entry: dict[str, object] = {
        "version": version,
        "title": version,
        "aliases": aliases,
    }
    remaining.insert(0, entry)
    return remaining


def write_versions(versions: list[dict[str, object]]) -> None:
    (PUBLISH / "versions.json").write_text(
        json.dumps(versions, indent=2) + "\n",
        encoding="utf-8",
    )


def write_root_redirect(target: str) -> None:
    target_url = f"{target}/"
    (PUBLISH / "index.html").write_text(
        f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <title>Redirecting</title>
  <noscript>
    <meta http-equiv="refresh" content="1; url={target_url}" />
  </noscript>
  <script>
    window.location.replace("{target_url}" + window.location.search + window.location.hash);
  </script>
</head>
<body>
  Redirecting to <a href="{target_url}">{target_url}</a>...
</body>
</html>
""",
        encoding="utf-8",
    )


def main() -> None:
    if VERSIONED.exists():
        shutil.rmtree(VERSIONED)
    if PUBLISH.exists():
        shutil.rmtree(PUBLISH)
    PUBLISH.mkdir(parents=True)

    run("uv", "run", "sphinx-build", "-W", "-b", "html", str(DOCS), str(VERSIONED))
    main_source = VERSIONED

    versions = fetch_existing_versions()
    mode = sys.argv[1] if len(sys.argv) > 1 else "dev"

    if mode == "dev":
        copy_tree(main_source, PUBLISH / "dev")
        dev_entry = {
            "version": "dev",
            "title": "dev",
            "aliases": [],
        }
        versions = [entry for entry in versions if entry.get("version") != "dev"]
        versions.insert(0, dev_entry)
    else:
        version = mode.removeprefix("v")
        parts = version.split(".")
        major_minor = ".".join(parts[:2]) if len(parts) >= 2 else version
        copy_tree(main_source, PUBLISH / version)
        aliases = [major_minor]
        if os.environ.get("GITHUB_EVENT_NAME") == "release":
            aliases.append("latest")
        elif sys.argv[2:] and sys.argv[2] == "latest":
            aliases.append("latest")

        copy_tree(main_source, PUBLISH / major_minor)
        if "latest" in aliases:
            copy_tree(main_source, PUBLISH / "latest")
        versions = merge_version_entry(versions, version, aliases)

    has_latest = any("latest" in entry.get("aliases", []) for entry in versions)
    write_root_redirect("latest" if has_latest else "dev")
    (PUBLISH / ".nojekyll").write_text("", encoding="utf-8")
    write_versions(versions)
    print(f"Published documentation layout: {PUBLISH}")


if __name__ == "__main__":
    main()
