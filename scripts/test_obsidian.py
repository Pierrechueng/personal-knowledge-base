#!/usr/bin/env python3
"""Check the generated Obsidian vault using only the Python standard library."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from build import load_public, repository_file_is_ignored
from build_obsidian import (
    CATEGORIES,
    DASHBOARDS,
    ENTRIES,
    MARKER,
    NOTES,
    ROOT,
    category_path,
    entry_path,
    private_path_marker,
    wiki,
)

CHECKS: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    if not condition:
        raise AssertionError(f"{name}: {detail}")
    CHECKS.append(name)


def generated_notes() -> list[Path]:
    return [
        *DASHBOARDS.values(),
        *ENTRIES.glob("*.md"),
        *CATEGORIES.glob("*.md"),
    ]


def public_notes() -> list[Path]:
    private_roots = (NOTES / "inbox", NOTES / "local")
    return [path for path in NOTES.rglob("*.md") if not any(path.is_relative_to(root) for root in private_roots)]


def unescape_wiki(text: str) -> str:
    result = []
    index = 0
    while index < len(text):
        if text[index] == "\\" and index + 1 < len(text) and text[index + 1] in "|]#\\":
            result.append(text[index + 1])
            index += 2
        else:
            result.append(text[index])
            index += 1
    return "".join(result)


def wiki_targets(text: str) -> list[str]:
    """Parse generated wikilinks without splitting escaped pipes or brackets."""
    targets = []
    cursor = 0
    while True:
        start = text.find("[[", cursor)
        if start < 0:
            break
        inner = []
        index = start + 2
        closed = False
        while index < len(text):
            if text[index] == "\\" and index + 1 < len(text):
                inner.extend((text[index], text[index + 1]))
                index += 2
                continue
            if text.startswith("]]", index):
                closed = True
                break
            if text[index] == "\n":
                break
            inner.append(text[index])
            index += 1
        if not closed:
            cursor = start + 2
            continue
        raw = "".join(inner)
        target = []
        position = 0
        while position < len(raw):
            if raw[position] == "\\" and position + 1 < len(raw):
                target.extend((raw[position], raw[position + 1]))
                position += 2
                continue
            if raw[position] in "|#":
                break
            target.append(raw[position])
            position += 1
        targets.append(unescape_wiki("".join(target)))
        cursor = index + 2
    return targets


def is_ignored(relative: str) -> bool:
    return subprocess.run(
        ["git", "check-ignore", "-q", "--", relative],
        cwd=ROOT,
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ).returncode == 0


def load_temporary_builder(root: Path):
    scripts = root / "scripts"
    scripts.mkdir(parents=True)
    target = scripts / "build_obsidian.py"
    shutil.copy2(Path(__file__).with_name("build_obsidian.py"), target)
    spec = importlib.util.spec_from_file_location("obsidian_test_builder", target)
    if spec is None or spec.loader is None:
        raise AssertionError("cannot load temporary Obsidian builder")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def hashes_by_relative_path(paths: list[Path], root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in paths
    }


def main() -> None:
    public = load_public()
    entries = {entry["id"]: entry for entry in public["entries"]}
    categories = {category["id"]: category for category in public["categories"]}

    expected_entries = {ROOT / entry_path(entry) for entry in entries.values()}
    actual_entries = set(ENTRIES.glob("*.md"))
    check("every public record has one generated entry note", actual_entries == expected_entries)
    expected_categories = {ROOT / category_path(category) for category in categories.values()}
    actual_categories = set(CATEGORIES.glob("*.md"))
    check("category indexes exactly match the public categories", actual_categories == expected_categories)
    check("all five dashboards exist", all(path.is_file() for path in DASHBOARDS.values()))

    notes = generated_notes()
    check("all generated notes carry the safety marker", all(MARKER in path.read_text("utf-8") for path in notes))
    all_public_notes = public_notes()
    check(
        "all public notes contain no private paths or file URLs",
        all(private_path_marker(path.read_text("utf-8")) is None for path in all_public_notes),
    )
    check("all public notes are regular non-symlinked files", all(path.is_file() and not path.is_symlink() for path in all_public_notes))
    check("no public note is hidden by Git ignore rules", all(not is_ignored(path.relative_to(ROOT).as_posix()) for path in all_public_notes))

    unresolved: list[tuple[str, str]] = []
    for note in notes:
        for target in wiki_targets(note.read_text("utf-8")):
            candidate = ROOT / target
            markdown_candidate = ROOT / f"{target}.md"
            if not candidate.exists() and markdown_candidate.exists():
                candidate = markdown_candidate
            if not candidate.is_file() or is_ignored(candidate.relative_to(ROOT).as_posix()):
                unresolved.append((note.relative_to(ROOT).as_posix(), target))
    check("every generated wikilink and embedded cover resolves to a public file", not unresolved, str(unresolved[:10]))

    for entry_id, entry in entries.items():
        note = ROOT / entry_path(entry)
        text = note.read_text("utf-8")
        check(f"{entry_id}: frontmatter id and H1 are preserved", f'entry_id: "{entry_id}"' in text and f"# {entry['title']}" in text)
        for related_id in entry["related"]:
            target = wiki(entry_path(entries[related_id]), entries[related_id]["title"])
            check(f"{entry_id}: related link {related_id} is present", target in text)
        for source in entry["sources"]:
            if source.get("url"):
                check(f"{entry_id}: public URL source is preserved", source["url"] in text)
            elif source.get("file"):
                target = wiki(source["file"], source["label"])
                check(f"{entry_id}: public file source is preserved", target in text)
        if entry.get("cover"):
            check(f"{entry_id}: cover is embedded", f"![[{entry['cover']}|" in text and (ROOT / entry["cover"]).is_file())
        category_text = (ROOT / category_path(categories[entry["category"]])).read_text("utf-8")
        check(f"{entry_id}: category index links back to the entry", wiki(entry_path(entry), entry["title"]) in category_text)

    outcomes = [entry for entry in entries.values() if any(source.get("url") for source in entry["sources"])]
    outcome_text = DASHBOARDS["outcomes"].read_text("utf-8")
    check(
        "public outcome dashboard lists exactly the verified entries",
        outcome_text.count("\n## ") == len(outcomes)
        and all(wiki(entry_path(entry), entry["title"]) in outcome_text for entry in outcomes),
    )
    check("home dashboard reflects current totals", f"{len(entries)} 条记录 · {len(categories)} 个主题" in DASHBOARDS["home"].read_text("utf-8"))

    app = json.loads((ROOT / ".obsidian" / "app.json").read_text("utf-8"))
    core = json.loads((ROOT / ".obsidian" / "core-plugins.json").read_text("utf-8"))
    graph = json.loads((ROOT / ".obsidian" / "graph.json").read_text("utf-8"))
    templates = json.loads((ROOT / ".obsidian" / "templates.json").read_text("utf-8"))
    check("new notes and attachments default to the private inbox", app["newFileFolderPath"] == "notes/inbox" and app["attachmentFolderPath"] == "notes/inbox/attachments")
    enabled_core = {name for name, enabled in core.items() if enabled} if isinstance(core, dict) else set(core)
    check("essential native Obsidian plugins are enabled", {"file-explorer", "global-search", "switcher", "graph", "backlink", "outgoing-link", "templates"} <= enabled_core)
    check(
        "graph and template configuration are valid",
        graph["search"] == "path:notes/"
        and templates["folder"] == "notes/templates"
        and all((ROOT / templates["folder"] / name).is_file() for name in ("公开长文.md", "复盘记录.md"))
        and "templates/" not in app.get("userIgnoreFilters", []),
    )
    check("generated notes do not require community plugins", all("```dataview" not in path.read_text("utf-8").lower() for path in notes))

    check("private inbox is ignored", is_ignored("notes/inbox/example.md"))
    check("private local-source notes are ignored", is_ignored("notes/local/example.md"))
    check("Obsidian workspace state is ignored", is_ignored(".obsidian/workspace.json"))
    check(
        "public file references reject private and ignored paths",
        all(repository_file_is_ignored(path) for path in ("notes/inbox/example.md", "notes/local/example.md", ".test-output/example.md"))
        and not repository_file_is_ignored("notes/README.md"),
    )
    local_index = ROOT / "notes" / "local" / "00-本机来源.md"
    if local_index.exists():
        check("generated local-source index is present only in the ignored directory", is_ignored("notes/local/00-本机来源.md") and "file:///" in local_index.read_text("utf-8"))

    check(
        "wikilink parser preserves escaped pipes, brackets and hashes",
        wiki_targets(r"[[notes/entries/A\|B\]C\#D#heading|alias\|name]]") == ["notes/entries/A|B]C#D"],
    )
    check("Windows absolute paths are recognized as private", private_path_marker(r"C:\private\file.md") is not None)

    with tempfile.TemporaryDirectory(prefix="obsidian-vault-test-") as temporary:
        temp_root = Path(temporary).resolve()
        builder = load_temporary_builder(temp_root)
        result = builder.build_vault(public)
        temp_notes = [*builder.DASHBOARDS.values(), *builder.ENTRIES.glob("*.md"), *builder.CATEGORIES.glob("*.md")]
        initial_hashes = hashes_by_relative_path(temp_notes, temp_root)
        check(
            "actual generated notes match a clean temporary build",
            hashes_by_relative_path(notes, ROOT) == initial_hashes,
        )

        unsafe_category = {"id": "TEST/CAT", "name": "研究/测试"}
        safe_category_path = builder.category_path(unsafe_category)
        check("category names cannot escape the categories directory", safe_category_path.parent == Path("notes/categories") and ".." not in safe_category_path.parts)
        try:
            builder.ensure_unique_paths([Path("notes/A.md"), Path("notes/a.md")], "test")
        except ValueError:
            case_collision_rejected = True
        else:
            case_collision_rejected = False
        check("case-insensitive note filename collisions are rejected", case_collision_rejected)

        manual = builder.ENTRIES / "ZZZ-MANUAL-NOTE-DO-NOT-DELETE.md"
        stale = builder.ENTRIES / "ZZZ-GENERATED-STALE.md"
        manual.write_text("# 手工笔记\n\n构建不应删除此文件。\n", encoding="utf-8")
        stale.write_text(f"---\ntags: [kb]\n---\n{MARKER}\n\n# 陈旧生成文件\n", encoding="utf-8")
        builder.build_vault(public)
        check("manual notes survive generated stale-file cleanup", manual.is_file())
        check("stale marked generated notes are removed", not stale.exists())

        protected = builder.INBOX / "write-protection-test.md"
        protected.write_text("manual content\n", encoding="utf-8")
        try:
            builder.write_generated(protected, "replacement\n")
        except ValueError:
            refused = True
        else:
            refused = False
        check("generator refuses to overwrite unmarked manual notes", refused and protected.read_text("utf-8") == "manual content\n")

        final_result = builder.build_vault(public)
        final_notes = [temp_root / relative for relative in initial_hashes]
        check(
            "Obsidian generation is deterministic",
            hashes_by_relative_path(final_notes, temp_root) == initial_hashes
            and final_result == result,
        )

    print(json.dumps({"status": "passed", "checks": len(CHECKS), "details": CHECKS}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
