"""Sphinx configuration for dash-streams documentation."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

project = "dash-streams"
copyright = "2026, Ravi Sharma"
author = "Ravi Sharma"
release = "0.1.0"

extensions = [
    "myst_parser",
    "sphinx_copybutton",
    "sphinx_multiversion",
]

source_suffix = {
    ".rst": "restructuredtext",
    ".md": "markdown",
}

exclude_patterns = ["_build"]

html_theme = "furo"
html_title = "dash-streams"
html_show_sourcelink = True

myst_enable_extensions = [
    "colon_fence",
    "deflist",
    "substitution",
]

html_theme_options = {
    "source_repository": "https://github.com/rakrsh/dash-streams/",
    "source_branch": "main",
    "source_directory": "docs/",
}

smv_branch_whitelist = r"^(main|docs/.*)$"
smv_tag_whitelist = r"^v\d+\.\d+\.\d+$"
smv_remote_whitelist = r"^origin$"
smv_released_pattern = r"^refs/tags/v.*$"
