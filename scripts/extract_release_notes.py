"""Extract user-facing release notes for GitHub releases."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHANGELOG = ROOT / "CHANGELOG.md"
PUBLIC_SECTIONS = {"Added", "Changed", "Fixed", "Deprecated", "Removed", "Security"}


def extract(version: str) -> str:
    text = CHANGELOG.read_text(encoding="utf-8")
    match = re.search(
        rf"^## \[{re.escape(version)}\][^\n]*\n(.*?)(?=^## \[|\Z)",
        text,
        flags=re.MULTILINE | re.DOTALL,
    )
    if not match:
        raise SystemExit(f"No CHANGELOG section found for {version}")

    section = match.group(1).strip()
    lines = section.splitlines()
    output = [f"# dash-streams {version}", "", "## Highlights", ""]
    include = False

    for line in lines:
        heading = re.fullmatch(r"### (.+)", line)
        if heading:
            include = heading.group(1) in PUBLIC_SECTIONS
            continue
        if include and line.strip():
            output.append(line)

    output.extend(
        [
            "",
            "## Links",
            "",
            "- [PyPI package](https://pypi.org/project/dash-streams/)",
            "- [Documentation](https://rakrsh.github.io/dash-streams/latest/)",
            "- [GitHub repository](https://github.com/rakrsh/dash-streams)",
        ]
    )
    return "\n".join(output).rstrip() + "\n"


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: extract_release_notes.py <version>")
    version = sys.argv[1].removeprefix("v")
    sys.stdout.write(extract(version))


if __name__ == "__main__":
    main()
