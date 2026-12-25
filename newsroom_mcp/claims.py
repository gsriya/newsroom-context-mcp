"""Checks the facts in a draft against source articles before it goes to an editor.

Extracts money/percentage figures, dates and attributed quotes, then marks each one
supported, unsupported, or misattributed (the quote exists but someone else said it).
"""
import re

from .models import Article, Claim, ClaimResult

MONEY = re.compile(r"£\d+(?:\.\d+)? (?:million|billion)|\b\d+(?:\.\d+)?%|\b\d+ trains")
DATE = re.compile(r"\b\d{1,2} (?:January|February|March|April|May|June|July|August|September|October|November|December) \d{4}\b")
QUOTE = re.compile(r"\"([^\"]+?)[,.]?\"\s*(?:said|told reporters,)\s+([A-Z][a-z]+ [A-Z][a-z]+)")


def extract(draft: str) -> list[Claim]:
    claims = [Claim(kind="number", text=m.group(0)) for m in MONEY.finditer(draft)]
    claims += [Claim(kind="date", text=m.group(0)) for m in DATE.finditer(draft)]
    claims += [Claim(kind="quote", text=m.group(1).strip(), speaker=m.group(2)) for m in QUOTE.finditer(draft)]
    return claims


def check(draft: str, sources: list[Article]) -> list[ClaimResult]:
    results = []
    for c in extract(draft):
        if c.kind in ("number", "date"):
            hit = next((a for a in sources if c.text in a.body or c.text in a.headline), None)
            results.append(ClaimResult(claim=c, status="supported" if hit else "unsupported",
                                       evidence=hit.id if hit else None,
                                       note="" if hit else f"'{c.text}' does not appear in any source"))
            continue
        # quote: must appear verbatim, and be attributed to the same person in that source
        same = [a for a in sources if c.text in a.body]
        if not same:
            results.append(ClaimResult(claim=c, status="unsupported", note="quote not found in any source"))
            continue
        right = next((a for a in same for m in QUOTE.finditer(a.body)
                      if m.group(1).strip() == c.text and m.group(2) == c.speaker), None)
        if right:
            results.append(ClaimResult(claim=c, status="supported", evidence=right.id))
        else:
            actual = next((m.group(2) for a in same for m in QUOTE.finditer(a.body) if m.group(1).strip() == c.text), "someone else")
            results.append(ClaimResult(claim=c, status="misattributed", evidence=same[0].id,
                                       note=f"source attributes this quote to {actual}"))
    return results
