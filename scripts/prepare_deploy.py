#!/usr/bin/env python3
"""Copy only public files into _site and reject private paths before deployment."""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "_site"
EXPECTED_SITE = ROOT / "_site"
PUBLIC_FILES = ("index.html", "share.jpg", "styles.css", "app.js", ".nojekyll")
PUBLIC_DATA = Path("data") / "knowledge.json"
TEXT_SUFFIXES = {".html", ".css", ".js", ".mjs", ".json"}
PRIVATE_MARKERS = ("/Users/", "file:///")


def fail(message: str) -> None:
    raise SystemExit(f"ERROR: {message}")


def require_file(relative: Path) -> None:
    path = ROOT / relative
    if not path.is_file():
        if relative == Path("share.jpg"):
            fail("share.jpg is missing; add the approved public social-sharing image before deployment.")
        fail(f"required public file is missing: {relative.as_posix()}")


def clean_site() -> None:
    """Remove only ROOT/_site, never a symlink or another resolved location."""
    try:
        resolved = SITE.resolve()
    except (OSError, RuntimeError) as error:
        fail(f"cannot resolve _site safely: {error}")
    if resolved != EXPECTED_SITE or resolved.parent != ROOT or resolved.name != "_site":
        fail(f"refusing to clean unexpected _site path: {resolved}")
    if SITE.is_symlink():
        fail("refusing to clean a symlinked _site directory")
    if SITE.exists():
        if not SITE.is_dir():
            fail("_site exists but is not a directory")
        shutil.rmtree(SITE)
    SITE.mkdir(parents=True)


def copy_public_files() -> None:
    for relative_text in PUBLIC_FILES:
        relative = Path(relative_text)
        require_file(relative)
    require_file(PUBLIC_DATA)
    if not (ROOT / "assets").is_dir():
        fail("required public directory is missing: assets/")

    clean_site()
    for relative_text in PUBLIC_FILES:
        shutil.copy2(ROOT / relative_text, SITE / relative_text)
    shutil.copytree(
        ROOT / "assets",
        SITE / "assets",
        ignore=shutil.ignore_patterns("local.html", "*.local.json", "__pycache__", "*.pyc"),
    )
    (SITE / "data").mkdir()
    shutil.copy2(ROOT / PUBLIC_DATA, SITE / PUBLIC_DATA)


def assert_public_contents() -> None:
    errors: list[str] = []
    files = [path for path in SITE.rglob("*") if path.is_file()]
    for path in files:
        relative = path.relative_to(SITE).as_posix()
        if path.name == "local.html" or path.name.endswith(".local.json"):
            errors.append(f"private file must not be deployed: {relative}")
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors.append(f"text file is not valid UTF-8: {relative}")
            continue
        for marker in PRIVATE_MARKERS:
            if marker in text:
                errors.append(f"private marker {marker!r} found in {relative}")
    if errors:
        fail("deployment privacy check failed:\n  - " + "\n  - ".join(errors))
    print(f"Prepared _site with {len(files)} public files; privacy checks passed.")


def main() -> None:
    copy_public_files()
    assert_public_contents()


if __name__ == "__main__":
    main()
