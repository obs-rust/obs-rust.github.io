#!/usr/bin/env -S uv run --script
"""uv run tools/test_budget.py"""

from __future__ import annotations

import unittest

from budget import CTX_LIMIT_KB, ctx_warning


class BudgetTest(unittest.TestCase):
    def test_it_warns_from_90_percent_on(self) -> None:
        self.assertEqual(ctx_warning(CTX_LIMIT_KB * 0.89), "")
        self.assertIn("90% of its", ctx_warning(CTX_LIMIT_KB * 0.9))
        self.assertIn("100% of its", ctx_warning(CTX_LIMIT_KB))


if __name__ == "__main__":
    unittest.main()
