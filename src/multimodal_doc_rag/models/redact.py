"""Mask phone-number-like digit strings in text sent to the reranker (ADR 0026).

Why: the reranker's provider route now rejects any request in which a phone-number-like
string appears (`403 Request blocked by content filter: [PHONE]`). The corpus has a few:
company phone numbers on 10-K cover pages, FAA contact numbers, and NOTAM date-time groups
such as `0707300100` (YYMMDDHHMM: ten digits, the length of a US phone number). One such
passage among the 30 candidates blocks the whole call, and the pipeline then falls back to
RRF order for that question.

Only the reranker's copy of the text is masked. The generator, the citations and the
database keep the original, so an answer can still quote a NOTAM time. A reranker judges
relevance, and a digit string is not what makes a passage relevant.
"""

import re

PLACEHOLDER = "[number]"

# Two shapes, both bounded so they don't eat into neighbouring words or numbers:
#  1. A formatted North American number: optional +1, then (405) 555-4149, 405-555-4149,
#     405.555.4149 or 405 555-4149. The last group must be separated, so a plain 7-digit
#     run or a page reference like "3-13" never matches.
#  2. A bare run of 10 or more digits (NOTAM date-time groups, long reference numbers).
#     Nine digits or fewer stay: years, amounts and counts are never that long without
#     separators, and they carry meaning a reranker can use.
_PHONE_LIKE = re.compile(
    r"(?<![\w-])(?:\+?1[\s.-]?)?(?:\(\d{3}\)\s?|\d{3}[\s.-])\d{3}[\s.-]\d{4}(?![\w-])"
    r"|(?<!\d)\d{10,}(?!\d)"
)


def mask_phone_like(text: str) -> str:
    """Replace each phone-number-like digit string with `PLACEHOLDER`."""
    return _PHONE_LIKE.sub(PLACEHOLDER, text)
