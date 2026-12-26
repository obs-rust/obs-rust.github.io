#!/usr/bin/env -S uv run --script
"""uv run tools/test_ledger.py"""

from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import ledger

LIST = """# Features ledger

## Features

### Audio

- **Louder.** Sound is louder. *All*, 2026-10-01.

## Fixed upstream bugs

### Audio

- Silence is no longer noisy. *Linux*, 2026-10-02.
"""
LINK = "[#7](https://github.com/obs-rust/obs-studio/issues/7)"


class LedgerTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.obs = Path(tmp.name) / "obs"
        (self.obs / ledger.FILES).mkdir(parents=True)
        self.git("init", "-q", "-b", "master")
        (self.obs / ledger.LIST).write_text(LIST)
        (self.obs / ledger.FILES / "README.md").write_text("# How\n")
        self.commit("start", "2026-12-23")

    def git(self, *args: str, date: str = "2026-12-23") -> None:
        env = {**os.environ, "GIT_COMMITTER_DATE": f"{date}T12:00:00Z", "GIT_AUTHOR_DATE": f"{date}T12:00:00Z"}
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                        *args], cwd=self.obs, check=True, env=env)

    def commit(self, subject: str, date: str) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", subject, date=date)

    def add(self, name: str, text: str) -> None:
        (self.obs / ledger.FILES / name).write_text(text)

    def test_without_files_the_text_is_unchanged(self) -> None:
        self.assertEqual(ledger.whole(self.obs, offline=True), LIST)

    def test_an_entry_gets_its_area_date_and_pr(self) -> None:
        self.add("7.md", f"# Features / Audio\n\n- **Clear.** No clicks.\n  *All*. Issue {LINK}.\n")
        self.commit("feat: clear (#70)", "2026-12-28")
        self.add("7.md", f"# Features / Audio\n\n- **Clear.** No clicks at all.\n  *All*. Issue {LINK}.\n")
        self.commit("feat: clearer (#71)", "2026-12-30")
        shallow = self.obs.parent / "shallow"
        self.git("clone", "-q", "--depth=1", self.obs.as_uri(), str(shallow))
        for obs in (self.obs, shallow):
            with self.subTest(obs.name):
                text = ledger.whole(obs, offline=False)
                self.assertIn("*All*, 2026-12-28. Issue", text)
                self.assertIn(f"PR [#70]({ledger.PULL}70).", text)
                order = ["**Louder.**", "**Clear.**", "## Fixed upstream bugs", "Silence"]
                self.assertEqual(sorted(order, key=text.index), order)

    def test_a_follow_up_link_keeps_the_first_pr(self) -> None:
        follow_up = f"PR [#71]({ledger.PULL}71)"
        self.add("7.md", f"# Features / Audio\n\n- **Clear.** No clicks.\n  *All*. Issue {LINK}.\n")
        self.commit("feat: clear (#70)", "2026-12-28")
        self.add("7.md", f"# Features / Audio\n\n- **Clear.** No clicks.\n  *All*. Issue {LINK}. {follow_up}.\n")
        self.commit("feat: clearer (#71)", "2026-12-30")
        text = ledger.whole(self.obs, offline=True)
        self.assertIn(follow_up, text)
        self.assertEqual(text.count(f"{ledger.PULL}70)"), 1)

    def test_a_pr_the_entry_links_is_not_added_again(self) -> None:
        for kind in ("pull", "issues"):
            with self.subTest(kind):
                bullet = f"- **Clear.** *All*. [#70](https://github.com/obs-rust/obs-studio/{kind}/70)."
                self.assertEqual(ledger.dated(bullet, ledger.Merge("2026-12-28", "70")).count("#70"), 1)

    def test_an_unknown_area_fails(self) -> None:
        self.add("7.md", f"# Features / Sound\n\n- **Clear.** *All*. Issue {LINK}.\n")
        with self.assertRaises(SystemExit):
            ledger.whole(self.obs, offline=True)


if __name__ == "__main__":
    unittest.main()
