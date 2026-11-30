"""The repo's Markdown, held to what a regex can check.

Every relative link resolves, down to the heading it names, and none points at a line number. The
guide's pages are all on the site, name nothing private, and draw the same on GitHub and on the site.
What a regex cannot read is prose, which docs/AGENTS.md covers."""

import re
import runpy
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SITE = runpy.run_path(str(ROOT / "docs" / "site" / "stage.py"))
GUIDE = sorted(page for page in ROOT.glob("guide/*.md") if page.name != "CLAUDE.md")
"""The guide's pages. guide/CLAUDE.md is none: it loads docs/AGENTS.md for whoever edits them."""

FENCE = re.compile(r"^ *```.*?^ *```", re.DOTALL | re.MULTILINE)
SPAN = re.compile(r"`[^`\n]*`")
# ponytail: inline links only. A reference-style one, `[x]: path`, passes unread; none is relative today.
LINK = re.compile(r"\]\(([^)\s#]*)(#[^)\s]*)?\)")
"""An inline link or image: its target, empty for a heading on its own page, and its anchor."""
HEADING = re.compile(r"^#{1,6} +(.+?) *$", re.MULTILINE)
URL = re.compile(r"[a-z][a-z0-9+-]*:")
"""A scheme, such as `https:`. It takes no `.`, so `view.py:12` reads as a path."""
LINE = re.compile(r"#L\d+|:\d+(-\d+)?$")
"""A line anchor, `#L42`, or a line suffix, `view.py:42`."""


def markdown() -> list[Path]:
    """Every Markdown file on disk that git tracks or would track, but the local notes: `*.local*` is
    untracked without being ignored."""
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "*.md", ":!*.local*"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return sorted(ROOT / name for name in listed.split("\0") if name and (ROOT / name).exists())


MARKDOWN = markdown()


def name(page: Path) -> str:
    return page.relative_to(ROOT).as_posix()


def links(page: Path) -> list[tuple[str, str]]:
    """Every link and image outside code, where a bracket is not Markdown: its target and anchor."""
    return LINK.findall(SPAN.sub("", FENCE.sub("", page.read_text(encoding="utf-8"))))


def anchors(page: Path) -> set[str]:
    """The anchors GitHub gives a page's headings: the text as drawn, without a link's target,
    lowercased, punctuation dropped, and each space a hyphen."""
    headings = HEADING.findall(FENCE.sub("", page.read_text(encoding="utf-8")))
    return {re.sub(r"[^\w\- ]", "", re.sub(r"\]\([^)]*\)", "", h).lower()).replace(" ", "-") for h in headings}


@pytest.mark.parametrize("page", MARKDOWN, ids=name)
def test_relative_links_resolve(page: Path):
    """To a file, or a directory such as tests/."""
    missing = [
        target for target, _ in links(page) if target and not URL.match(target) and not (page.parent / target).exists()
    ]
    assert not missing, f"{name(page)}: nothing at {missing}"


@pytest.mark.parametrize("page", MARKDOWN, ids=name)
def test_every_anchor_names_a_heading(page: Path):
    """A renamed heading breaks every link to it, on whichever page."""
    broken = []
    for target, anchor in links(page):
        path = page.parent / target if target else page
        if anchor and not URL.match(target) and path.suffix == ".md" and path.is_file():
            if anchor[1:] not in anchors(path):
                broken.append(target + anchor)
    assert not broken, f"{name(page)}: no heading for {broken}"


@pytest.mark.parametrize("page", MARKDOWN, ids=name)
def test_no_link_points_at_a_line(page: Path):
    """A line number moves with every edit above it, and nothing notices, while a symbol survives a
    grep: link the file and name the symbol."""
    lines = [
        target + anchor
        for target, anchor in links(page)
        if LINE.search(anchor) or (not URL.match(target) and LINE.search(target))
    ]
    assert not lines, f"{name(page)}: {lines}"


def test_every_guide_page_is_on_the_site():
    """The site stages only the pages zensical.toml's nav lists, so a page left off it is missing from
    the site, and every link to it quietly goes to GitHub instead."""
    missing = sorted({name(page) for page in GUIDE}.difference(SITE["pages"]()))
    assert not missing, f"zensical.toml's nav does not list {missing}"


def test_the_readme_lists_every_guide_page():
    """GitHub and PyPI show the README with no nav beside it, so its list is how a reader there finds
    a page of the guide."""
    listed = {target for target, _ in links(ROOT / "README.md")}
    missing = sorted(name(page) for page in GUIDE if name(page) not in listed)
    assert not missing, f"README.md links no {missing}"


def test_the_guide_names_nothing_private():
    """The guide is for people using the tools, who never meet `_quiet`, `view._serve_requests` or
    `editor::Form`: how the code does it belongs to the internals under docs/."""
    for page in GUIDE:
        prose = FENCE.sub("", page.read_text(encoding="utf-8"))
        private = [code for code in re.findall(r"`([^`\n]+)`", prose) if re.search(r"(^|\W)_\w|::", code)]
        assert not private, f"{name(page)}: {private}"


def test_the_guide_lists_the_mcp_tools(tmp_path):
    """guide/agents.md's table of tools is drawn from their docstrings as the site is staged."""
    SITE["stage"](tmp_path)
    page = (tmp_path / "guide" / "agents.md").read_text(encoding="utf-8")
    assert "mcp-tools" not in page, "guide/agents.md's mcp-tools markers were not replaced"
    assert re.search(r"^\| `check_spec` \| \w", page, re.MULTILINE), "the staged table has no check_spec row"


def test_the_readme_on_pypi_links_nothing_relative():
    """PyPI shows the wheel's README, which CI rewrites first, where a relative link resolves
    against pypi.org. An HTML `src` or `href` is not rewritten, so it has to be a URL already."""
    prose = FENCE.sub("", SITE["readme"]())
    relative = re.findall(r'\]\((?![a-z][a-z0-9+.-]*:|#)[^)]*\)|(?:src|href)="(?![a-z][a-z0-9+.-]*:|#)[^"]*"', prose)
    assert not relative, f"relative on PyPI: {relative}"


def test_every_diagram_is_described():
    """Mermaid makes a diagram's accTitle and accDescr its SVG's title and description: what a
    screen reader says for it, on GitHub and on the site alike."""
    for page in SITE["pages"]():
        text = (ROOT / page).read_text(encoding="utf-8")
        for diagram in re.findall(r"^```mermaid\n(.*?)^```", text, re.DOTALL | re.MULTILINE):
            assert "accTitle:" in diagram and "accDescr" in diagram, f"{page}: a diagram with no accTitle or accDescr"


def test_every_nested_list_nests_on_the_site():
    """GitHub nests a list item indented two spaces, and the site, Python-Markdown, only one indented
    four: at two, the site draws it as an item of the list above."""
    for page in SITE["pages"]():
        prose = FENCE.sub("", (ROOT / page).read_text(encoding="utf-8"))
        for item in re.findall(r"^( +)(?:[-*+]|\d+[.)]) ", prose, re.MULTILINE):
            assert len(item) % 4 == 0, f"{page}: a list item indented {len(item)} spaces, not a multiple of four"
