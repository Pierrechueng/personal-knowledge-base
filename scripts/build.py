#!/usr/bin/env python3
"""Build the public site and Obsidian notes, with optional strict local sources."""

from __future__ import annotations

import copy
import json
import re
import subprocess
import sys
from collections import Counter
from datetime import date
from html import escape
from pathlib import Path, PurePosixPath
from urllib.parse import quote

from build_obsidian import build_vault

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "knowledge.json"
OVERLAY_PATH = ROOT / "data" / "knowledge.local.json"
TEMPLATE_PATH = ROOT / "templates" / "index.template.html"
PUBLIC_OUTPUT = ROOT / "index.html"
LOCAL_OUTPUT = ROOT / "local.html"
REQUIRED = {"id", "title", "category", "kind", "date", "status", "summary", "facts", "tags", "sources", "related"}
FORBIDDEN_PARTS = {
    ".credentials.json", "master.key", ".git-credentials", ".gitconfig", "Cookies",
    "Local Storage", "Sessions", "node_modules", ".git", "__pycache__"
}
ID_PATTERN = re.compile(r"^[A-Z][A-Z0-9-]{2,80}$")
ARGS = set(sys.argv[1:])
CHECK_LOCAL = "--check-local" in ARGS
LOCAL_MODE = CHECK_LOCAL or "--local" in ARGS
WARNINGS: list[str] = []


def fail(errors: list[str]) -> None:
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    raise SystemExit(1)


def repository_file_is_ignored(text: str) -> bool:
    """Reject private/ignored public references; use Git when metadata is available."""
    resolved = (ROOT / text).resolve()
    if not resolved.is_relative_to(ROOT):
        return False
    relative = resolved.relative_to(ROOT).as_posix()
    private_files = {"local.html", "data/knowledge.local.json", "data/covers.local.json"}
    private_roots = (
        "notes/inbox/", "notes/local/", "_site/", ".test-output/", "backups/",
        ".obsidian/cache/", ".obsidian/plugins/", ".obsidian/themes/",
    )
    if relative in private_files or relative.startswith(private_roots):
        return True
    if not (ROOT / ".git").exists():
        return False
    try:
        result = subprocess.run(
            ["git", "check-ignore", "-q", "--", relative],
            cwd=ROOT,
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except FileNotFoundError:
        return False
    return result.returncode == 0


def safe_repository_file(text: str, label: str, errors: list[str]) -> None:
    resolved = (ROOT / text).resolve()
    if (
        PurePosixPath(text).is_absolute()
        or Path(text).is_absolute()
        or not resolved.is_relative_to(ROOT)
        or not resolved.is_file()
        or repository_file_is_ignored(text)
        or any(part in text for part in FORBIDDEN_PARTS)
    ):
        errors.append(f"{label}: expected a safe existing relative file: {text}")


def validate_source(source: dict, label: str, allow_path: bool, errors: list[str]) -> None:
    has_path = bool(source.get("path"))
    has_url = bool(source.get("url"))
    has_file = bool(source.get("file"))
    if sum((has_path, has_url, has_file)) != 1:
        errors.append(f"{label}: each source needs exactly one of path, url or file")
        return
    if not source.get("label", "").strip():
        errors.append(f"{label}: source label is required")
    if has_path and not allow_path:
        errors.append(f"{label}: public data must not contain a local path")
    if has_url and not source["url"].startswith(("https://", "http://")):
        errors.append(f"{label}: source url must use HTTP(S)")
    if has_file:
        safe_repository_file(source["file"], label, errors)
    if has_path:
        path_text = source["path"]
        if any(part in path_text for part in FORBIDDEN_PARTS):
            errors.append(f"{label}: forbidden sensitive source path")
        if not PurePosixPath(path_text).is_absolute():
            errors.append(f"{label}: local source path must be an absolute macOS/POSIX path")
        elif not Path(path_text).exists():
            message = f"{label}: local source is not present on this computer: {path_text}"
            if CHECK_LOCAL:
                errors.append(message)
            else:
                WARNINGS.append(message)


def validate(data: dict, allow_paths: bool) -> dict:
    errors: list[str] = []
    categories = {category["id"]: category for category in data["categories"]}
    entries = data["entries"]
    ids = [entry.get("id", "") for entry in entries]
    for duplicate, count in Counter(ids).items():
        if count > 1:
            errors.append(f"duplicate entry id: {duplicate}")

    known_ids = set(ids)
    for index, entry in enumerate(entries, start=1):
        label = entry.get("id") or f"entry #{index}"
        missing = REQUIRED - entry.keys()
        if missing:
            errors.append(f"{label}: missing fields {sorted(missing)}")
            continue
        if not ID_PATTERN.fullmatch(entry["id"]):
            errors.append(f"{label}: id must use uppercase letters, numbers and hyphens")
        if entry["category"] not in categories:
            errors.append(f"{label}: unknown category {entry['category']}")
        try:
            date.fromisoformat(entry["date"])
        except (ValueError, TypeError):
            errors.append(f"{label}: date must be YYYY-MM-DD")
        if not entry["summary"].strip() or not entry["facts"] or not entry["tags"]:
            errors.append(f"{label}: summary, facts and tags must not be empty")
        if not entry["sources"] and not entry.get("sourceNote", "").strip():
            errors.append(f"{label}: provide a public source or a sourceNote explaining the private source")
        if entry.get("featured") and not entry.get("cover"):
            errors.append(f"{label}: featured entries need a cover")
        if entry.get("cover"):
            safe_repository_file(entry["cover"], label, errors)
        for related in entry["related"]:
            if related not in known_ids:
                errors.append(f"{label}: unknown related id {related}")
            if related == entry["id"]:
                errors.append(f"{label}: cannot relate to itself")
        for source in entry["sources"]:
            validate_source(source, label, allow_paths, errors)

    if errors:
        fail(errors)
    return data


def load_public() -> dict:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    validate(data, allow_paths=False)
    return data


def load_local(public: dict) -> dict:
    if not OVERLAY_PATH.is_file():
        fail(["local mode requires data/knowledge.local.json; this private file is intentionally not committed"])
    overlay = json.loads(OVERLAY_PATH.read_text(encoding="utf-8"))
    if overlay.get("version") != 1 or not isinstance(overlay.get("entrySources"), dict):
        fail(["local overlay must contain version: 1 and an entrySources object"])
    local = copy.deepcopy(public)
    known = {entry["id"] for entry in local["entries"]}
    unknown = set(overlay["entrySources"]) - known
    if unknown:
        fail([f"local overlay contains unknown entry ids: {sorted(unknown)}"])
    for entry in local["entries"]:
        private_sources = overlay["entrySources"].get(entry["id"], [])
        if not isinstance(private_sources, list):
            fail([f"{entry['id']}: local overlay sources must be an array"])
        entry["sources"].extend(copy.deepcopy(private_sources))
    validate(local, allow_paths=True)
    return local


def source_href(source: dict) -> str:
    if source.get("url"):
        return source["url"]
    if source.get("file"):
        return quote(source["file"], safe="/")
    return "file://" + quote(source["path"], safe="/:")


def render_public_actions(entry: dict, class_name: str = "entry-actions") -> str:
    sources = [source for source in entry["sources"] if source.get("url")]
    if not sources:
        return ""
    links = []
    for index, source in enumerate(sources):
        style = "primary" if index == 0 else "secondary"
        links.append(
            f'''<a class="btn btn--{style} entry-action" href="{escape(source['url'], quote=True)}" target="_blank" rel="noopener noreferrer">{escape(source['label'])}<span aria-hidden="true">↗</span></a>'''
        )
    return f'<div class="{class_name}" role="group" aria-label="公开成果入口">{"".join(links)}</div>'


def render_hero_outcome(entries: list[dict]) -> str:
    for entry in entries:
        website = next((source for source in entry["sources"] if source.get("url") and source["label"] == "打开网站"), None)
        if website:
            return f'''<a class="hero-outcome-link link" href="{escape(website['url'], quote=True)}" target="_blank" rel="noopener noreferrer">直接体验 {escape(entry['title'])} <span aria-hidden="true">↗</span></a>'''
    return ""


def render_hero_entries(entries: list[dict], categories: dict) -> str:
    return "\n".join(
        f'''<a class="hero-record" href="#entry-{escape(entry['id'], quote=True)}">
          <span class="hero-record__copy"><strong>{escape(entry['title'])}</strong><small>{escape(categories[entry['category']]['name'])} · {escape(entry['kind'])}</small></span>
          <time datetime="{escape(entry['date'], quote=True)}">{escape(entry['date'])}</time>
        </a>'''
        for entry in entries
    )


def render_topic_rows(categories: dict, counts: Counter) -> str:
    return "\n".join(
        f'''<a class="topic-row" href="#library" data-topic-link="{escape(category_id, quote=True)}">
          <span class="topic-row__name">{escape(category['name'])}</span>
          <span class="topic-row__description">{escape(category['description'])}</span>
          <span class="topic-row__count">{counts[category_id]} 条</span>
        </a>'''
        for category_id, category in categories.items()
    )


def render_featured(entry: dict, category_name: str) -> str:
    cover_alt = escape(entry.get("coverAlt", ""), quote=True)
    return f'''<article class="featured-entry card" data-entry-id="{escape(entry['id'], quote=True)}">
      <a class="featured-main" href="#entry-{escape(entry['id'], quote=True)}">
        <div class="featured-copy">
          <span class="t-label">{escape(category_name)} / {escape(entry['kind'])}</span>
          <h3>{escape(entry['title'])}</h3>
          <p>{escape(entry['summary'])}</p>
        </div>
        <div class="featured-media panel"><img class="frame__img" src="{escape(entry['cover'], quote=True)}" width="960" height="540" loading="lazy" alt="{cover_alt}"></div>
      </a>
      {render_public_actions(entry, "entry-actions featured-actions")}
    </article>'''


def render_card(entry: dict, category_name: str, id_titles: dict[str, str]) -> str:
    entry_id = escape(entry["id"], quote=True)
    search_text = " ".join([
        entry["title"], entry["summary"], entry["kind"], entry["status"], category_name,
        *entry["facts"], *entry["tags"], entry.get("sourceNote", "")
    ])
    facts = "".join(f"<li>{escape(fact)}</li>" for fact in entry["facts"])
    tags = "".join(f"<li>{escape(tag)}</li>" for tag in entry["tags"])
    sources = "".join(
        f'''<a class="source-link link" href="{escape(source_href(source), quote=True)}" target="_blank" rel="noopener"><span>{escape(source['label'])}</span></a>'''
        for source in entry["sources"]
    )
    if not sources:
        sources = f'<p class="source-note">{escape(entry.get("sourceNote", "来源未公开。"))}</p>'
    related = ""
    if entry["related"]:
        links = "".join(
            f'<a class="related-link link" href="#entry-{escape(related_id, quote=True)}">{escape(id_titles[related_id])}</a>'
            for related_id in entry["related"]
        )
        related = f'<div class="related-list"><span class="related-label">关联记录</span>{links}</div>'
    cover = ""
    if entry.get("cover"):
        cover_alt = escape(entry.get("coverAlt", ""), quote=True)
        cover = f'<img class="entry-cover" src="{escape(entry["cover"], quote=True)}" width="960" height="540" loading="lazy" alt="{cover_alt}">'
    has_public_outcome = any(source.get("url") for source in entry["sources"])
    return f'''<article class="entry-card" id="entry-{entry_id}" tabindex="-1" data-category="{escape(entry['category'], quote=True)}" data-date="{escape(entry['date'], quote=True)}" data-title="{escape(entry['title'], quote=True)}" data-search="{escape(search_text, quote=True)}" data-public-outcome="{str(has_public_outcome).lower()}" data-has-cover="{str(bool(entry.get('cover'))).lower()}">
      <div class="entry-meta"><span class="entry-category">{escape(category_name)}</span><time datetime="{escape(entry['date'], quote=True)}">{escape(entry['date'])}</time></div>
      {cover}
      <h3>{escape(entry['title'])}</h3>
      <p class="entry-summary">{escape(entry['summary'])}</p>
      <ul class="entry-tags" aria-label="标签">{tags}</ul>
      <div class="entry-kind"><span>{escape(entry['kind'])}</span><span>{escape(entry['status'])}</span></div>
      {render_public_actions(entry)}
      <details class="entry-details">
        <summary>查看记录与来源</summary>
        <ul class="entry-facts">{facts}</ul>
        <div class="source-list">{sources}</div>
        {related}
      </details>
    </article>'''


def render(data: dict, source_mode: str) -> str:
    categories = {category["id"]: category for category in data["categories"]}
    entries = data["entries"]
    counts = Counter(entry["category"] for entry in entries)
    featured = [entry for entry in entries if entry.get("featured")]
    id_titles = {item["id"]: item["title"] for item in entries}
    site = data["site"]
    scope = "本地完整版：可打开本机来源；此文件不会上传。" if source_mode == "local" else "公开脱敏版：本机路径未公开。"
    replacements = {
        "entry_count": str(len(entries)),
        "category_count": str(len(categories)),
        "updated": escape(site["updated"]),
        "repository": escape(site["repository"], quote=True),
        "public_url": escape(site["url"], quote=True),
        "share_url": escape(site["url"] + "share.jpg", quote=True),
        "source_mode": source_mode,
        "source_scope_text": scope,
        "hero_entries": render_hero_entries(featured, categories),
        "hero_outcome": render_hero_outcome(featured),
        "topic_rows": render_topic_rows(categories, counts),
        "featured_entries": "\n".join(render_featured(entry, categories[entry["category"]]["name"]) for entry in featured),
        "category_filters": "\n".join(
            f'<button class="filter-button" type="button" data-category="{escape(category_id, quote=True)}" aria-pressed="false">{escape(category["name"])} <span>{counts[category_id]}</span></button>'
            for category_id, category in categories.items()
        ),
        "entry_cards": "\n".join(render_card(entry, categories[entry["category"]]["name"], id_titles) for entry in entries),
    }
    html = TEMPLATE_PATH.read_text(encoding="utf-8")
    for key, value in replacements.items():
        html = html.replace("{{" + key + "}}", value)
    html = re.sub(r"[ \t]+$", "", html, flags=re.MULTILINE)
    unresolved = re.findall(r"\{\{[^}]+\}\}", html)
    if unresolved:
        fail([f"unresolved template placeholders: {unresolved}"])
    if source_mode == "public" and ("/Users/" in html or "file:///" in html):
        fail(["privacy check: public HTML contains a local path or file URL"])
    return html


def build() -> None:
    if ARGS - {"--local", "--check-local"}:
        fail([f"unknown arguments: {sorted(ARGS - {'--local', '--check-local'})}"])
    public = load_public()
    local = load_local(public) if LOCAL_MODE else None
    PUBLIC_OUTPUT.write_text(render(public, "public"), encoding="utf-8")
    vault = build_vault(public, local)
    print(f"Validated {len(public['entries'])} public entries across {len(public['categories'])} categories.")
    print(f"Generated index.html ({PUBLIC_OUTPUT.stat().st_size:,} bytes), with no local paths.")
    print(f"Generated Obsidian notes: {vault['entries']} entries, {vault['categories']} categories, {vault['dashboards']} dashboards.")
    if local is not None:
        LOCAL_OUTPUT.write_text(render(local, "local"), encoding="utf-8")
        print(f"Generated local.html ({LOCAL_OUTPUT.stat().st_size:,} bytes), with private sources; do not commit it.")
        print(f"Generated ignored Obsidian local-source index: {vault['local_entries']} entries, {vault['local_sources']} sources; do not commit it.")
    for warning in WARNINGS:
        print(f"WARNING: {warning}")


if __name__ == "__main__":
    build()
