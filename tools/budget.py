"""The size limit of llms-ctx.txt, for build.py and check.py (DESIGN.md §7, §8)."""

from __future__ import annotations

# The bundle has to fit a 128k-token window with room for a question.
CTX_LIMIT_KB = 350
CTX_WARN_KB = CTX_LIMIT_KB * 0.9


def ctx_warning(kb: float) -> str:
    """What to say about a bundle of `kb` that is near the limit; empty below 90 % of it."""
    if kb < CTX_WARN_KB:
        return ""
    return (f"llms-ctx.txt is {kb:.0f} KB, {kb / CTX_LIMIT_KB:.0%} of its {CTX_LIMIT_KB} KB limit; "
            "over the limit the site stops deploying (tools/budget.py)")
