#!/usr/bin/env python3
"""Generate a sanitized Obsidian vault from data/knowledge.json.

The public JSON remains canonical. Generated notes are deterministic and marked so
stale generated files can be removed without touching manually authored notes.
Private local sources are written only below the ignored notes/local/ directory.
"""

from __future__ import annotations

import argparse
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path, PurePosixPath
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT / "notes"
ENTRIES = NOTES / "entries"
CATEGORIES = NOTES / "categories"
LOCAL = NOTES / "local"
INBOX = NOTES / "inbox"
MARKER = "%% obsidian-generated: v1 %%"
PRIVATE_MARKERS = ("/Users/", "/home/", "/Volumes/", "/private/", "/var/folders/", "file://")
WINDOWS_PATH = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]")
DASHBOARDS = {
    "home": NOTES / "00-开始这里.md",
    "all": NOTES / "01-全部条目.md",
    "topics": NOTES / "02-主题导航.md",
    "outcomes": NOTES / "03-公开成果.md",
    "recent": NOTES / "04-最近更新.md",
}


def private_path_marker(text: str) -> str | None:
    for marker in PRIVATE_MARKERS:
        if marker in text:
            return marker
    match = WINDOWS_PATH.search(text)
    return match.group(0) if match else None


def yaml_string(value: object) -> str:
    """JSON strings are valid YAML double-quoted scalars."""
    return json.dumps(str(value), ensure_ascii=False)


def yaml_list(values: list[object]) -> list[str]:
    if not values:
        return ["  []"]
    return [f"  - {yaml_string(value)}" for value in values]


def frontmatter(fields: list[tuple[str, object, bool]]) -> str:
    lines = ["---"]
    for key, value, is_list in fields:
        if is_list:
            lines.append(f"{key}:")
            lines.extend(yaml_list(list(value)))
        elif isinstance(value, bool):
            lines.append(f"{key}: {str(value).lower()}")
        elif isinstance(value, int):
            lines.append(f"{key}: {value}")
        else:
            lines.append(f"{key}: {yaml_string(value)}")
    lines.append("---")
    return "\n".join(lines)


def safe_component(text: str, fallback: str) -> str:
    value = unicodedata.normalize("NFC", text)
    value = re.sub(r'[<>:"/\\|?*\[\]#^\x00-\x1f]', "-", value)
    value = re.sub(r"\s+", " ", value).strip(" .-")
    return value[:100].rstrip(" .") or fallback


def safe_filename(entry: dict) -> str:
    return f"{entry['id']} {safe_component(entry['title'], '记录')}.md"


def normalize_tag(value: str) -> str:
    value = re.sub(r"\s+", "-", value.strip())
    value = re.sub(r"[^\w\-\u4e00-\u9fff]+", "-", value, flags=re.UNICODE)
    return value.strip("-") or "未分类"


def wiki(path: Path | str, label: str, embed: bool = False) -> str:
    path_text = PurePosixPath(path).as_posix() if isinstance(path, str) else path.as_posix()
    if path_text.endswith(".md"):
        path_text = path_text[:-3]
    target = path_text.replace("|", "\\|").replace("]", "\\]")
    alias = label.replace("|", "\\|").replace("]", "\\]")
    return f"{'!' if embed else ''}[[{target}|{alias}]]"


def external_link(label: str, url: str) -> str:
    safe_label = label.replace("[", "\\[").replace("]", "\\]")
    destination = url.replace("<", "%3C").replace(">", "%3E")
    return f"[{safe_label}](<{destination}>)"


def table_cell(text: str) -> str:
    return " ".join(text.splitlines()).replace("|", "\\|")


def quote_block(text: str) -> str:
    return "\n".join(f"> {line}" if line else ">" for line in text.splitlines())


def entry_path(entry: dict) -> Path:
    return Path("notes") / "entries" / safe_filename(entry)


def category_path(category: dict) -> Path:
    filename = f"{safe_component(category['id'], 'category')} {safe_component(category['name'], '主题')}.md"
    return Path("notes") / "categories" / filename


def entry_link(entry: dict, label: str | None = None) -> str:
    return wiki(entry_path(entry), label or entry["title"])


def render_entry(entry: dict, categories: dict[str, dict], entries: dict[str, dict], updated: str) -> str:
    category = categories[entry["category"]]
    tags = ["kb", f"category/{entry['category']}"]
    tags.extend(f"topic/{normalize_tag(tag)}" for tag in entry["tags"])
    aliases = [entry["title"], entry["id"]]
    fields = [
        ("aliases", aliases, True),
        ("entry_id", entry["id"], False),
        ("category", entry["category"], False),
        ("category_name", category["name"], False),
        ("kind", entry["kind"], False),
        ("date", entry["date"], False),
        ("status", entry["status"], False),
        ("updated", updated, False),
        ("tags", tags, True),
        ("keywords", entry["tags"], True),
        ("source_status", "public" if entry["sources"] else "local-only", False),
        ("featured", bool(entry.get("featured")), False),
        ("related_ids", entry["related"], True),
    ]
    if entry.get("cover"):
        fields.append(("cover", entry["cover"], False))

    lines = [
        frontmatter(fields),
        MARKER,
        "",
        f"# {entry['title']}",
        "",
        f"- **主题**：{wiki(category_path(category), category['name'])}",
        f"- **记录日期**：{entry['date']} · **状态**：{entry['status']} · **类型**：{entry['kind']}",
        "",
        "> [!abstract] 内容摘要",
        quote_block(entry["summary"]),
        "",
    ]
    if entry.get("cover"):
        alt = entry.get("coverAlt", "")
        lines.extend([wiki(entry["cover"], alt or entry["title"], embed=True), ""])
        if alt:
            lines.extend([f"*{alt}*", ""])

    lines.extend(["## 已核对的事实与边界", ""])
    lines.extend(f"- {fact}" for fact in entry["facts"])
    lines.extend(["", "## 公开来源", ""])
    if entry["sources"]:
        for source in entry["sources"]:
            if source.get("url"):
                lines.append(f"- {external_link(source['label'], source['url'])}")
            elif source.get("file"):
                lines.append(f"- {wiki(source['file'], source['label'])}")
            else:
                raise ValueError(f"{entry['id']}: public note received a non-public source")
        lines.append("")
    else:
        lines.extend(["> [!note] 来源说明", quote_block(entry.get("sourceNote", "来源未公开。")), ""])

    lines.extend(["## 关联记录", ""])
    if entry["related"]:
        for related_id in entry["related"]:
            related = entries[related_id]
            lines.append(f"- {entry_link(related)} · {related['kind']}")
    else:
        lines.append("本条暂未登记关联记录。")
    lines.extend([
        "",
        "---",
        f"{wiki(DASHBOARDS['home'].relative_to(ROOT), '返回知识库首页')} · {wiki(DASHBOARDS['all'].relative_to(ROOT), '浏览全部条目')}",
        "",
        "<!-- 由 data/knowledge.json 自动生成；请修改数据源后运行 python3 scripts/build.py，不要直接编辑本文件。 -->",
        "",
    ])
    return "\n".join(lines)


def render_home(public: dict, paths: dict[str, Path]) -> str:
    site = public["site"]
    entries = public["entries"]
    counts = Counter(entry["category"] for entry in entries)
    lines = [
        frontmatter([("tags", ["kb", "dashboard"], True), ("updated", site["updated"], False)]),
        MARKER,
        "",
        "# 个人知识库",
        "",
        f"> [!success] {len(entries)} 条记录 · {len(public['categories'])} 个主题",
        f"> {site['description']}",
        f"> 数据更新至 {site['updated']}。公开脱敏笔记与本机私有来源分离。",
        "",
        "## 快速入口",
        "",
        f"- {wiki(DASHBOARDS['all'].relative_to(ROOT), '全部条目')}：按主题浏览全部 {len(entries)} 条记录。",
        f"- {wiki(DASHBOARDS['topics'].relative_to(ROOT), '主题导航')}：进入 {len(public['categories'])} 个主题索引。",
        f"- {wiki(DASHBOARDS['outcomes'].relative_to(ROOT), '公开成果')}：直接打开已公开的网站和源码。",
        f"- {wiki(DASHBOARDS['recent'].relative_to(ROOT), '最近更新')}：按记录日期查看近期内容。",
        f"- [打开公开网站]({site['url']}) · [查看公开仓库]({site['repository']})",
        "",
        "## 主题",
        "",
    ]
    for category in public["categories"]:
        lines.append(f"- {wiki(category_path(category), category['name'])}（{counts[category['id']]}）：{category['description']}")
    featured = [entry for entry in entries if entry.get("featured")]
    lines.extend(["", "## 精选记录", ""])
    for entry in featured:
        lines.append(f"- {entry_link(entry)}：{entry['summary']}")
    lines.extend([
        "",
        "## 在 Obsidian 中使用",
        "",
        "1. `Cmd/Ctrl + O` 快速切换笔记；`Cmd/Ctrl + Shift + F` 全文搜索。",
        "2. 打开反向链接、出链或关系图，沿关联记录继续阅读。",
        "3. 新想法先存入 `notes/inbox/`；该目录和其中的附件默认被 Git 忽略。",
        "4. 要形成公开知识，先核对材料并编辑 `data/knowledge.json`，再运行 `python3 scripts/build.py`。",
        "5. 本机原件只在原始资料所在电脑通过 `python3 scripts/build.py --check-local` 生成私有索引，不能提交或同步到公开仓库。",
        "",
        "<!-- 此首页由构建脚本生成。手工长文放在 notes/ 下非生成目录，避免被覆盖。 -->",
        "",
    ])
    return "\n".join(lines)


def render_all(public: dict, paths: dict[str, Path]) -> str:
    entries = public["entries"]
    lines = [
        frontmatter([("tags", ["kb", "dashboard"], True), ("updated", public["site"]["updated"], False)]),
        MARKER,
        "",
        "# 全部条目",
        "",
        f"共 {len(entries)} 条；分类与顺序来自 `data/knowledge.json`。",
        "",
    ]
    for category in public["categories"]:
        group = [entry for entry in entries if entry["category"] == category["id"]]
        lines.extend([f"## {category['name']}（{len(group)}）", ""])
        for entry in group:
            lines.append(f"- {entry_link(entry)} · `{entry['date']}` · {table_cell(entry['status'])}")
            lines.append(f"  {entry['summary']}")
        lines.append("")
    return "\n".join(lines)


def render_topics(public: dict, paths: dict[str, Path]) -> str:
    counts = Counter(entry["category"] for entry in public["entries"])
    lines = [
        frontmatter([("tags", ["kb", "dashboard"], True), ("updated", public["site"]["updated"], False)]),
        MARKER,
        "",
        "# 主题导航",
        "",
    ]
    for category in public["categories"]:
        lines.extend([
            f"## {wiki(category_path(category), category['name'])} · {counts[category['id']]} 条",
            "",
            category["description"],
            "",
        ])
    return "\n".join(lines)


def render_outcomes(public: dict, paths: dict[str, Path]) -> str:
    entries = [entry for entry in public["entries"] if any(source.get("url") for source in entry["sources"])]
    lines = [
        frontmatter([("tags", ["kb", "dashboard", "public-outcomes"], True), ("updated", public["site"]["updated"], False)]),
        MARKER,
        "",
        "# 公开成果",
        "",
        f"当前 {len(entries)} 条记录具有已登记的公开网址。没有公开地址的记录不会生成虚假入口。",
        "",
    ]
    for entry in entries:
        lines.extend([f"## {entry_link(entry)}", "", entry["summary"], ""])
        for source in entry["sources"]:
            if source.get("url"):
                lines.append(f"- {external_link(source['label'], source['url'])}")
        lines.append("")
    return "\n".join(lines)


def render_recent(public: dict, paths: dict[str, Path]) -> str:
    entries = sorted(public["entries"], key=lambda entry: (entry["date"], entry["id"]), reverse=True)
    lines = [
        frontmatter([("tags", ["kb", "dashboard"], True), ("updated", public["site"]["updated"], False)]),
        MARKER,
        "",
        "# 最近更新",
        "",
        "按材料或项目的记录日期排序，不代表实时状态。",
        "",
        "| 日期 | 记录 | 主题 | 状态 |",
        "|---|---|---|---|",
    ]
    categories = {category["id"]: category for category in public["categories"]}
    for entry in entries:
        lines.append(f"| {entry['date']} | {entry_link(entry)} | {table_cell(categories[entry['category']]['name'])} | {table_cell(entry['status'])} |")
    lines.append("")
    return "\n".join(lines)


def render_category(category: dict, entries: list[dict]) -> str:
    lines = [
        frontmatter([
            ("tags", ["kb", "category-index", f"category/{category['id']}"], True),
            ("category", category["id"], False),
            ("entry_count", len(entries), False),
        ]),
        MARKER,
        "",
        f"# {category['name']}",
        "",
        category["description"],
        "",
        f"共 {len(entries)} 条记录。",
        "",
    ]
    for entry in sorted(entries, key=lambda item: (item["date"], item["id"]), reverse=True):
        lines.extend([
            f"## {entry_link(entry)}",
            "",
            f"`{entry['date']}` · {entry['kind']} · {entry['status']}",
            "",
            entry["summary"],
            "",
        ])
    lines.extend([wiki(DASHBOARDS["topics"].relative_to(ROOT), "返回主题导航"), ""])
    return "\n".join(lines)


def render_local_index(local: dict) -> tuple[str, int, int]:
    rows = []
    entry_count = 0
    source_count = 0
    for entry in local["entries"]:
        private_sources = [source for source in entry["sources"] if source.get("path")]
        if not private_sources:
            continue
        entry_count += 1
        rows.extend([f"## {entry_link(entry)}", ""])
        for source in private_sources:
            href = "file://" + quote(source["path"], safe="/:")
            rows.append(f"- {external_link(source['label'], href)}")
            source_count += 1
        rows.append("")
    lines = [
        frontmatter([("tags", ["kb", "local-only"], True)]),
        MARKER,
        "",
        "# 本机来源索引",
        "",
        "> [!warning] 私有文件",
        "> 本文件由本机覆盖层生成，包含绝对路径和 file URL。notes/local/ 已被 Git 忽略，不得复制到公开笔记、提交或部署。",
        "",
        f"共 {entry_count} 条记录、{source_count} 个本机来源。",
        "",
        *rows,
    ]
    return "\n".join(lines), entry_count, source_count


def write_generated(path: Path, content: str) -> None:
    resolved = path.resolve()
    if not resolved.is_relative_to(NOTES.resolve()):
        raise ValueError(f"refusing to write outside notes/: {path}")
    if path.is_symlink():
        raise ValueError(f"refusing to replace symlink: {path}")
    if path.exists():
        if not path.is_file():
            raise ValueError(f"generated note path is not a file: {path}")
        if MARKER not in path.read_text(encoding="utf-8"):
            raise ValueError(f"refusing to overwrite a manually authored note: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def clean_stale_generated(directory: Path, expected: set[Path]) -> None:
    if not directory.is_dir():
        return
    for path in directory.glob("*.md"):
        if path.is_symlink():
            raise ValueError(f"refusing to clean a symlinked note: {path}")
        if path not in expected and path.is_file() and MARKER in path.read_text(encoding="utf-8"):
            path.unlink()


def ensure_unique_paths(paths: list[Path], label: str) -> None:
    normalized = [unicodedata.normalize("NFC", path.as_posix()).casefold() for path in paths]
    if len(set(normalized)) != len(normalized):
        raise ValueError(f"Obsidian {label} filenames are not unique")


def build_vault(public: dict, local: dict | None = None) -> dict[str, int]:
    """Build public notes and optionally the ignored local-source index."""
    entries_by_id = {entry["id"]: entry for entry in public["entries"]}
    categories_by_id = {category["id"]: category for category in public["categories"]}
    paths = {entry_id: entry_path(entry) for entry_id, entry in entries_by_id.items()}
    ensure_unique_paths(list(paths.values()), "entry")
    category_paths = [category_path(category) for category in public["categories"]]
    ensure_unique_paths(category_paths, "category")

    outputs: dict[Path, str] = {}
    for entry in public["entries"]:
        outputs[ROOT / paths[entry["id"]]] = render_entry(entry, categories_by_id, entries_by_id, public["site"]["updated"])
    for category in public["categories"]:
        group = [entry for entry in public["entries"] if entry["category"] == category["id"]]
        outputs[ROOT / category_path(category)] = render_category(category, group)
    outputs[DASHBOARDS["home"]] = render_home(public, paths)
    outputs[DASHBOARDS["all"]] = render_all(public, paths)
    outputs[DASHBOARDS["topics"]] = render_topics(public, paths)
    outputs[DASHBOARDS["outcomes"]] = render_outcomes(public, paths)
    outputs[DASHBOARDS["recent"]] = render_recent(public, paths)

    for path, content in outputs.items():
        marker = private_path_marker(content)
        if marker:
            raise ValueError(f"private path marker {marker!r} in public Obsidian output: {path}")
        write_generated(path, content)
    clean_stale_generated(ENTRIES, {path for path in outputs if path.parent == ENTRIES})
    clean_stale_generated(CATEGORIES, {path for path in outputs if path.parent == CATEGORIES})
    INBOX.joinpath("attachments").mkdir(parents=True, exist_ok=True)

    result = {
        "entries": len(public["entries"]),
        "categories": len(public["categories"]),
        "dashboards": len(DASHBOARDS),
        "local_entries": 0,
        "local_sources": 0,
    }
    if local is not None:
        content, local_entries, local_sources = render_local_index(local)
        write_generated(LOCAL / "00-本机来源.md", content)
        result["local_entries"] = local_entries
        result["local_sources"] = local_sources
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-local", action="store_true", help="validate private paths and generate the ignored local-source index")
    args = parser.parse_args()
    import build as web_build

    public = web_build.load_public()
    local = web_build.load_local(public) if args.check_local else None
    result = build_vault(public, local)
    print(f"Generated Obsidian notes: {result['entries']} entries, {result['categories']} categories, {result['dashboards']} dashboards.")
    if local is not None:
        print(f"Generated ignored local-source index: {result['local_entries']} entries, {result['local_sources']} sources; do not commit it.")


if __name__ == "__main__":
    main()
