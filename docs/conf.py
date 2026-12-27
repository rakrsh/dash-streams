"""Sphinx configuration for dash-streams documentation."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

project = "dash-streams"
copyright = "2026, Ravi Sharma"
author = "Ravi Sharma"
release = "0.2.dev0"

extensions = [
    "sphinx_copybutton",
    "sphinx_multiversion",
]

source_suffix = {
    ".rst": "restructuredtext",
}

exclude_patterns = ["_build"]
master_doc = "index"
root_doc = "index"

html_theme = "furo"
html_title = "dash-streams"
html_show_sourcelink = True

html_theme_options = {
    "source_repository": "https://github.com/rakrsh/dash-streams/",
    "source_branch": "main",
    "source_directory": "docs/",
}

html_static_path = ["_static"]
html_css_files = ["version-switcher.css"]
html_js_files = ["version-switcher.js"]

smv_branch_whitelist = r"^main$"
smv_tag_whitelist = r"^v\d+\.\d+\.\d+$"
smv_remote_whitelist = r"^$"
smv_released_pattern = r"^refs/tags/v.*$"
