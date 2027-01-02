"""The whole features ledger of an obs-studio checkout, as one text.

docs/features.md holds the entries up to 2026-12-25. Each later entry is a file,
docs/features.d/<issue>.md: a heading "# <section> / <area>", then one bullet
(obs-rust/obs-studio#7825). The files carry no merge date and need no PR link;
both come from the commit that added the file.
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

LIST = "docs/features.md"
FILES = "docs/features.d"
# A day before the first file could land: a shallow checkout is deepened to here.
SINCE = "2026-12-24"
PLATFORMS = re.compile(r"(?<!\*)\*(?:All|Linux|Windows|macOS)\b[^*]*\*(?!\*)(?!,\s*\d{4}-)")
PULL = "https://github.com/obs-rust/obs-studio/pull/"


@dataclass(frozen=True, slots=True)
class Merge:
    """The commit that added an entry's file."""

    date: str
    pr: str


def _git(obs: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(obs), *args], capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(f"ledger: git {args[0]} failed in {obs}: {done.stderr.strip()}")
    return done.stdout


def merges(obs: Path, offline: bool) -> dict[str, Merge]:
    """Path -> the commit that added it."""
    if not offline and _git(obs, "rev-parse", "--is-shallow-repository").strip() == "true":
        _git(obs, "fetch", "-q", "--no-tags", f"--shallow-since={SINCE}", "origin", _git(obs, "rev-parse", "HEAD").strip())
    log = _git(obs, "log", "--diff-filter=A", "--no-renames", "--name-only", "--format=%x00%cs %s", "--", FILES)
    found: dict[str, Merge] = {}
    for record in log.split("\0")[1:]:
        head, *paths = record.strip().splitlines()
        pr = re.search(r"\(#(\d+)\)$", head)
        for path in filter(None, paths):
            found[path] = Merge(head[:10], pr[1] if pr else "")  # newest first: the oldest commit wins
    return found


def dated(bullet: str, merge: Merge | None) -> str:
    if merge is None:
        return bullet
    bullet = PLATFORMS.sub(lambda m: f"{m[0]}, {merge.date}", bullet, count=1)
    # A follow-up PR adds its own link, so only the merge's own number counts (issues/N redirects to pull/N).
    if merge.pr and not re.search(rf"obs-rust/obs-studio/(?:pull|issues)/{merge.pr}\b", bullet):
        bullet += f"\n  PR [#{merge.pr}]({PULL}{merge.pr})."
    return bullet


def whole(obs: Path, offline: bool) -> str:
    """docs/features.md with each file's entry at the end of its area."""
    text = (obs / LIST).read_text()
    files = sorted((p for p in (obs / FILES).glob("*.md") if p.name != "README.md"),
                   key=lambda p: (int(p.stem.split("-")[0]), p.name))
    if not files:
        return text
    added = merges(obs, offline)
    entries: dict[str, list[str]] = {}
    for p in files:
        head, _, bullet = p.read_text().strip().partition("\n")
        entries.setdefault(head.removeprefix("# "), []).append(dated(bullet.strip(), added.get(f"{FILES}/{p.name}")))
    out: list[str] = []
    section = area = ""
    for line in [*text.splitlines(), "## "]:
        if line.startswith(("## ", "### ")):
            if mine := entries.pop(area, []):
                while out and not out[-1].strip():
                    out.pop()
                out += ["", *mine, ""]
            title = line.lstrip("#").strip()
            section = title if line.startswith("## ") else section
            area = title if line.startswith("## ") else f"{section} / {title}"
        out.append(line)
    if entries:
        raise SystemExit(f"ledger: {FILES} names areas that {LIST} does not have: {sorted(entries)}")
    return "\n".join(out[:-1]).rstrip("\n") + "\n"
