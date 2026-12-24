#!/usr/bin/env python3
"""Mechanical CI guard for the Four-Layer Repo Documentation Architecture."""

from __future__ import annotations

from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
MAX_AGENTS_BYTES = 6144
UPWARD_CHECK = "git rev-parse --show-superproject-working-tree"
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
INLINE_CODE_RE = re.compile(r"(`+)([^`]|(?!(?<!`)\1(?!`))`)*?\1")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
SKIP_PREFIXES = ("http://", "https://", "mailto:", "data:", "javascript:", "#")
HOST_PATH_RE = re.compile(
    "/" + "home" + "/|"
    + "/" + "Users" + "/|"
    + "C:" + r"\\" + "Users" + r"\\|"
    + "@~" + "/"
)


def extract_links(md_path: Path, errors: list[str], check_targets: bool = True) -> set[Path]:
    targets: set[Path] = set()
    in_fence = False
    fence_char = ""
    fence_len = 0
    for lineno, raw_line in enumerate(md_path.read_text(encoding="utf-8").splitlines(), 1):
        fence = FENCE_RE.match(raw_line)
        if fence:
            marker = fence.group(1)
            if not in_fence:
                in_fence, fence_char, fence_len = True, marker[0], len(marker)
                continue
            if marker[0] == fence_char and len(marker) >= fence_len and raw_line.strip() == marker:
                in_fence = False
                continue
        if in_fence:
            continue
        cleaned = INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), raw_line)
        for raw in LINK_RE.findall(cleaned):
            href = raw.strip().split()[0]
            if not href or href.lower().startswith(SKIP_PREFIXES):
                continue
            rel_md = md_path.relative_to(ROOT)
            if href.lower().startswith("file://"):
                if check_targets:
                    errors.append(f"disallowed file:// link in {rel_md}:{lineno}: {href}")
                continue
            path_part = unquote(href.split("#", 1)[0].split("?", 1)[0])
            if not path_part:
                continue
            if path_part.startswith("/"):
                if check_targets:
                    errors.append(f"absolute filesystem link in {rel_md}:{lineno}: {href}")
                continue
            target = (md_path.parent / path_part).resolve()
            if not target.is_relative_to(ROOT.resolve()):
                if check_targets:
                    errors.append(f"link escapes repo root in {rel_md}:{lineno}: {href}")
                continue
            if check_targets and not target.exists():
                errors.append(f"broken link in {rel_md}:{lineno}: {href}")
            targets.add(target)
    return targets


def check_host_paths(md_path: Path, errors: list[str]) -> None:
    rel_md = md_path.relative_to(ROOT)
    for lineno, line in enumerate(md_path.read_text(encoding="utf-8").splitlines(), 1):
        if HOST_PATH_RE.search(line):
            errors.append(f"host-local path leak in {rel_md}:{lineno}")


def main() -> int:
    errors: list[str] = []
    agents = ROOT / "AGENTS.md"
    claude = ROOT / "CLAUDE.md"
    ledger = ROOT / "docs" / "README.md"

    if not agents.is_file():
        return _fail(["missing AGENTS.md"])
    size = len(agents.read_bytes())
    if size > MAX_AGENTS_BYTES:
        errors.append(f"AGENTS.md exceeds {MAX_AGENTS_BYTES}-byte cap ({size} bytes)")
    if UPWARD_CHECK not in agents.read_text(encoding="utf-8"):
        errors.append(f"AGENTS.md missing upward superproject check ({UPWARD_CHECK})")
    if not claude.exists() or claude.resolve() != agents.resolve():
        errors.append("CLAUDE.md must exist and resolve to AGENTS.md")
    if not ledger.is_file():
        return _fail(errors + ["missing docs/README.md"])

    ledger_text = ledger.read_text(encoding="utf-8")
    for required_section in ("User-Approved Anchors", "Active Docs Routing Table"):
        if required_section not in ledger_text:
            errors.append(f"docs/README.md missing required ledger section: {required_section}")

    if ledger.resolve() not in extract_links(agents, errors):
        errors.append("AGENTS.md does not link to docs/README.md")
    indexed = extract_links(ledger, errors)

    tracked = subprocess.check_output(["git", "ls-files", "*.md"], cwd=ROOT, text=True).splitlines()
    tracked_docs = sorted(
        rel
        for rel in tracked
        if rel.startswith("docs/") and rel != "docs/README.md"
    )
    for rel in tracked_docs:
        doc = (ROOT / rel).resolve()
        if not doc.is_file():
            continue
        if doc not in indexed:
            errors.append(f"orphan doc not linked in docs/README.md: {rel}")
        head = "\n".join(doc.read_text(encoding="utf-8").splitlines()[:10])
        if "Status:" not in head or "Authority:" not in head:
            errors.append(f"missing Status:/Authority: in first 10 lines: {rel}")

    active_link_docs = sorted(
        rel
        for rel in tracked
        if rel in {"AGENTS.md", "README.md", "README_CN.md"}
        or rel.startswith("docs/")
    )
    for rel in active_link_docs:
        md_path = ROOT / rel
        if md_path.is_file() and not md_path.is_symlink():
            if rel not in {"AGENTS.md", "docs/README.md"}:
                extract_links(md_path, errors)
            check_host_paths(md_path, errors)

    if errors:
        return _fail(errors)
    print(
        f"OK: AGENTS.md={size}B, {len(tracked_docs)} doc(s) indexed with metadata, "
        f"{len(active_link_docs)} active Markdown file(s) verified."
    )
    return 0


def _fail(errors: list[str]) -> int:
    print("FAIL:\n- " + "\n- ".join(errors), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
