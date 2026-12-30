"""
Password policy: length first, then a check against common passwords.

Follows NIST SP 800-63B / OWASP guidance: no composition rules (upper/lower/
digit/symbol), long passphrases welcome, and well-known or trivially guessable
passwords rejected. Only passwords that meet the minimum length can reach the
common-password check, so the list holds *base words*: "Password123!" and
"P@ssw0rd2024" are both rejected because they reduce to "password".
"""
import re
from typing import Optional

PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 256

# Words behind the most frequent passwords in public breach corpora.
_COMMON_BASES = frozenset(
    """
    password passwort passwordpassword mypassword thepassword passcode passphrase
    qwerty qwertyuiop qwertyqwerty qwertyui qwertz azerty azertyuiop asdfghjkl
    asdfgh asdfasdf zxcvbnm zxcvbn qazwsx qazwsxedc qweasd qweasdzxc qweqwe
    admin administrator adminadmin root superuser superadmin sysadmin user username
    login letmein letmeinnow welcome welcomeback changeme changemenow changeit
    default guest test testing testtest tester temp temporary example sample secret
    topsecret trustno iloveyou iloveyouu loveyou lovely princess sunshine monkey
    dragon master shadow football baseball basketball soccer hockey superman batman
    spiderman pokemon starwars michael jennifer jordan charlie andrew ashley jessica
    daniel anthony hunter ranger harley buster killer freedom whatever computer
    internet samsung google facebook microsoft apple linkedin access flower cheese
    summer winter spring autumn monday january december hello helloworld hellohello
    abc abcabc abcd abcdef abcdefg abcdefgh abcdefghi abcdefghij abcdefghijkl
    correcthorsebatterystaple lumina luminaanalytics analytics
    """.split()
)

_LEET = str.maketrans({"@": "a", "4": "a", "0": "o", "1": "i", "3": "e", "$": "s", "5": "s", "7": "t", "!": "i"})
_KEY_RUNS = (
    "abcdefghijklmnopqrstuvwxyz",
    "01234567890123456789",
    "qwertyuiopasdfghjklzxcvbnm",
    "1qaz2wsx3edc4rfv5tgb6yhn7ujm",
    "qazwsxedcrfvtgbyhnujm",
    "1q2w3e4r5t6y7u8i9o0p",
)


def _reduce(value: str) -> str:
    """Drop everything that is not a letter (in any script)."""
    return "".join(ch for ch in value if ch.isalpha())


def _is_repetitive(value: str) -> bool:
    """True for 'aaaaaaaaaaaa', 'abcabcabcabc' and similar short repeating units."""
    if len(set(value)) <= 2:
        return True
    return any(
        value == (value[:size] * (len(value) // size + 1))[: len(value)]
        for size in range(1, min(5, len(value) // 2 + 1))
    )


def _is_key_run(value: str) -> bool:
    return any(value in run or value in run[::-1] for run in _KEY_RUNS)


def is_common_password(password: str) -> bool:
    lowered = password.strip().lower()
    if not lowered or _is_repetitive(lowered) or _is_key_run(lowered):
        return True
    # Digits and symbols around a common word do not make it uncommon.
    trimmed = re.sub(r"^[\W\d_]+|[\W\d_]+$", "", lowered)
    candidates = {_reduce(lowered), _reduce(trimmed.translate(_LEET)), _reduce(lowered.translate(_LEET))}
    return any(c == "" or c in _COMMON_BASES for c in (candidates - {""} or {""}))


def password_policy_error(
    password: str, *, email: Optional[str] = None, full_name: Optional[str] = None
) -> Optional[str]:
    """Return a user-facing message when the password is not acceptable, else None."""
    if len(password) < PASSWORD_MIN_LENGTH:
        return f"Password must be at least {PASSWORD_MIN_LENGTH} characters."
    if len(password) > PASSWORD_MAX_LENGTH:
        return f"Password must be at most {PASSWORD_MAX_LENGTH} characters."
    if is_common_password(password):
        return "This password is too common or easy to guess. Please choose a different one."

    lowered = password.lower()
    personal = {re.sub(r"\s+", "", (full_name or "").lower())}
    if email:
        personal |= {email.lower(), email.split("@")[0].lower()}
    stripped = re.sub(r"^[\W\d_]+|[\W\d_]+$", "", lowered)
    if lowered in personal or (stripped and stripped in personal):
        return "Password must not be your name or email address."
    return None
