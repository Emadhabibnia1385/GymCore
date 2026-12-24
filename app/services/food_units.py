"""How a unit of food is written: whole words, so a student reads it without a key."""

from __future__ import annotations

import re

_PLAIN = (
    (r"^(یک|هر|معادل)\s+", ""), (r"^(یک|هر)\s+", ""),  # «یک هر تکه» loses both words
    (r"^ق غ\b|قاش[قض] غ(ذا ?خوری)?(?=\s|$)", "قاشق غذاخوری"),
    (r"^ق چ\b|قاش[قض] چای ?\S*خ\S*", "قاشق چای‌خوری"),
    (r"^ق م\b|قاش[قض] مربا ?خوری", "قاشق مرباخوری"),
    (r"کف گیر", "کفگیر"), (r"^(سهم|پرس) \(115 گرم\)$", r"\1"),
    (r"^تکه / قوطی کبریت$", "قوطی کبریت"), (r" / لقمه$", ""), (r"^لقمه ای$", "لقمه"),
    (r"^قطعه$", "تکه"), (r"^(تکه|برش)?\s*/?\s*\d+\s*(در|×|\*|x)\s*\d+.*$", "تکه"),
    (r"[،,]\s*", " "),
)
_WEIGHED = re.compile(r"(^|\d|صد)\s*(گرم|کرم)$")


def plain(text: str) -> str:
    """«یک ق غ» → «قاشق غذاخوری». Empty when the unit is itself a weight, like «100 گرم»."""
    name = " ".join(text.replace("\u200c", " ").split())
    if _WEIGHED.search(name):
        return ""
    for pattern, word in _PLAIN:
        name = re.sub(pattern, word, name)
    return " ".join(name.split())[:30]
