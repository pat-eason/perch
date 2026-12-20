"""The docs site's own checks that need no browser or Node (`pnpm check` does the rest)."""

import importlib.util
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DOCS = REPO / "docs"


def load_capture():
    spec = importlib.util.spec_from_file_location("docs_capture", DOCS / "scripts" / "capture.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_screenshot_is_used_and_every_used_one_exists(capsys):
    assert load_capture().check() == 0, capsys.readouterr().out


def test_included_files_start_at_a_paragraph():
    """SHOPPING.md and ASSEMBLY.md are included from a line number, past their title and intro.

    If lines are added or removed above it, the site would start mid-paragraph or skip a section.
    """
    includes = []
    for page in sorted(DOCS.rglob("*.md")):
        if "node_modules" in page.parts:
            continue
        for path, start in re.findall(r"<!--@include: ([^{]+)\{(\d+),\}-->", page.read_text()):
            includes.append((page, (page.parent / path).resolve(), int(start)))
    assert {p.name for _, p, _ in includes} == {"SHOPPING.md", "ASSEMBLY.md"}
    for page, source, start in includes:
        lines = source.read_text().splitlines()
        where = f"{page.relative_to(REPO)} includes {source.name} from line {start}"
        assert lines[start - 2] == "", f"{where}, but line {start - 1} isn't blank"
        assert lines[start - 1].strip(), f"{where}, which is blank"
        skipped = [line for line in lines[: start - 1] if line.startswith("#")]
        assert skipped == lines[:1], f"{where}, which skips a heading: {skipped[1:]}"
