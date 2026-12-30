"""Check that generated text only contains numbers that occur in its evidence."""
import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any, List, Set

_NUMBER = re.compile(r"(?<![\w.])[-+\u2212]?\d[\d,]*(?:\.\d+)?(?:[eE][-+]?\d+)?")


def _numbers(text: str) -> List[Decimal]:
    found = []
    for token in _NUMBER.findall(text):
        try:
            found.append(abs(Decimal(token.replace(",", "").replace("\u2212", "-"))))
        except InvalidOperation:
            continue
    return found


def ungrounded_numbers(text: str, evidence: Any) -> List[str]:
    """
    Numbers in `text` that are not in `evidence`. A number counts as grounded when an
    evidence value (or the same value as a percentage) rounds to it at the precision used.
    """
    source = evidence if isinstance(evidence, str) else json.dumps(evidence, default=str)
    values: Set[Decimal] = set()
    for value in _numbers(source):
        values.update((value, value * 100))
    missing = []
    # Markdown list numbering ("1. ") is layout, not a claim.
    for number in _numbers(re.sub(r"(?m)^\s*\d+[.)]\s", "", text)):
        unit = Decimal(1).scaleb(number.as_tuple().exponent)
        if not any(abs(value - number) <= unit / 2 for value in values):
            missing.append(str(number))
    return missing
