"""High-level transliteration API and script detection.

Public entry points::

    detect_script("Salam")             -> "latn"
    to_latin("Салам")                  -> "Salam"
    to_cyrillic("Salam")               -> "Салам"
    convert("Салам", target="latn")    -> "Salam"
    convert("Салам", source="cyrl", target="arab")  # via Latin
"""

from __future__ import annotations

import unicodedata
from typing import Literal

from . import tables
from ._engine import Transliterator

# Script codes follow ISO 15924 (lowercased).
ScriptCode = Literal[
    "latn",
    "cyrl",
    "arab",
    "unknown",
]

LATIN: ScriptCode = "latn"
CYRILLIC: ScriptCode = "cyrl"
ARABIC: ScriptCode = "arab"
UNKNOWN: ScriptCode = "unknown"

# --- Pre-built transliterators (direct pairs) -------------------------
_CYRL_TO_LATN = Transliterator(
    tables.CYRILLIC_TO_LATIN,
    exceptions=tables.CYRILLIC_TO_LATIN_EXCEPTIONS,
    name="cyrl->latn",
)
_LATN_TO_CYRL = Transliterator(
    tables.LATIN_TO_CYRILLIC,
    exceptions=tables.LATIN_TO_CYRILLIC_EXCEPTIONS,
    name="latn->cyrl",
)
_LATN_TO_ARAB = Transliterator(tables.LATIN_TO_ARABIC, name="latn->arab")
_ARAB_TO_LATN = Transliterator(tables.ARABIC_TO_LATIN, name="arab->latn")

# Latin is the pivot script: every pair is composed through it.
_DIRECT: dict[tuple[ScriptCode, ScriptCode], Transliterator] = {
    (CYRILLIC, LATIN): _CYRL_TO_LATN,
    (LATIN, CYRILLIC): _LATN_TO_CYRL,
    (LATIN, ARABIC): _LATN_TO_ARAB,
    (ARABIC, LATIN): _ARAB_TO_LATN,
}


# --- Script detection -------------------------------------------------
# Actual Unicode blocks used by Latin-script letters, including the
# extended blocks that cover Turkmen and other Turkic orthographies.
_LATIN_RANGES = (
    (0x0041, 0x005A),  # Basic Latin uppercase
    (0x0061, 0x007A),  # Basic Latin lowercase
    (0x00C0, 0x024F),  # Latin-1 Supplement + Extended-A/B
    (0x0250, 0x02AF),  # IPA Extensions
    (0x1D00, 0x1DBF),  # Phonetic Extensions
    (0x1E00, 0x1EFF),  # Latin Extended Additional
    (0x2C60, 0x2C7F),  # Latin Extended-C
    (0xA720, 0xA7FF),  # Latin Extended-D
    (0xAB30, 0xAB6F),  # Latin Extended-E
    (0xFB00, 0xFB06),  # Latin ligatures
    (0x10780, 0x107BF),  # Latin Extended-F
    (0x1DF00, 0x1DFFF),  # Latin Extended-G
)

_CYRILLIC_RANGES = (
    (0x0400, 0x052F),  # Cyrillic + Cyrillic Supplement
)

_ARABIC_RANGES = (
    (0x0600, 0x06FF),  # Arabic
    (0x0750, 0x077F),  # Arabic Supplement
    (0x0870, 0x089F),  # Arabic Extended-B
    (0x08A0, 0x08FF),  # Arabic Extended-A
    (0xFB50, 0xFDFF),  # Arabic Presentation Forms-A
    (0xFE70, 0xFEFF),  # Arabic Presentation Forms-B
)

_OTHER = "other"

# Unify common Persian/Arabic letter variants before table lookup.
_ARABIC_VARIANTS = str.maketrans(
    {
        "\u064a": "\u06cc",  # ARABIC YEH -> FARSI YEH
        "\u0649": "\u06cc",  # ALEF MAKSURA -> FARSI YEH
        "\u06a9": "\u0643",  # KEHEH -> ARABIC KAF
    }
)


def _in_ranges(code: int, ranges: tuple[tuple[int, int], ...]) -> bool:
    return any(start <= code <= end for start, end in ranges)


def _normalize_arabic(text: str) -> str:
    """Normalize Arabic-script input before transliteration lookup."""
    text = unicodedata.normalize("NFKC", text)
    out = []
    for ch in text:
        if ch == "\u0640":
            continue
        code = ord(ch)
        if unicodedata.category(ch).startswith("M") and _in_ranges(
            code, _ARABIC_RANGES
        ):
            continue
        out.append(ch)
    return "".join(out).translate(_ARABIC_VARIANTS)


def _classify_char(ch: str) -> str | None:
    if not ch.isalpha():
        return None
    code = ord(ch)
    if _in_ranges(code, _CYRILLIC_RANGES):
        return CYRILLIC
    if _in_ranges(code, _ARABIC_RANGES):
        return ARABIC
    if _in_ranges(code, _LATIN_RANGES):
        return LATIN
    # Alphabetic characters from scripts we do not transliterate
    # (Greek, Hebrew, CJK, Hangul, ...) are tracked separately.
    return _OTHER


def detect_script(text: str) -> ScriptCode:
    """Return the dominant supported script of ``text``.

    Returns one of ``latn``, ``cyrl``, ``arab``, or ``unknown``.  Only
    alphabetic characters are counted.  Other alphabetic scripts (for
    example Greek, Hebrew, CJK, or Hangul) are treated as ``other`` and
    yield ``unknown`` when they dominate.  Ties between supported
    scripts are resolved in the order Latin, Cyrillic, Arabic.
    """
    counts: dict[str, int] = {
        LATIN: 0,
        CYRILLIC: 0,
        ARABIC: 0,
        _OTHER: 0,
    }
    for ch in text:
        kind = _classify_char(ch)
        if kind is not None:
            counts[kind] += 1
    known_counts = (counts[LATIN], counts[CYRILLIC], counts[ARABIC])
    if counts[_OTHER] > max(known_counts):
        return UNKNOWN
    if not any(counts.values()):
        return UNKNOWN
    return max((LATIN, CYRILLIC, ARABIC), key=lambda k: counts[k])


# --- Conversion -------------------------------------------------------
_KNOWN_SCRIPTS = (LATIN, CYRILLIC, ARABIC, UNKNOWN)


def _validate_script(name: str, parameter: str) -> ScriptCode:
    normalized = name.lower()
    if normalized not in _KNOWN_SCRIPTS:
        raise ValueError(
            f"invalid {parameter} script: {name!r} "
            "(expected latn, cyrl, arab, or unknown)"
        )
    return normalized


def convert(
    text: str, *, source: ScriptCode | None = None, target: ScriptCode = LATIN
) -> str:
    """Convert ``text`` from ``source`` script to ``target`` script.

    ``source`` is auto-detected when omitted.
    Pairs without a direct table are routed through
    Latin (e.g. Cyrillic -> Arabic = Cyrillic -> Latin -> Arabic).
    Raises ``ValueError`` for unknown script codes and for an
    ``unknown`` target.
    """
    src = _validate_script(
        source if source is not None else detect_script(text), "source"
    )
    tgt = _validate_script(target, "target")
    if tgt == UNKNOWN:
        raise ValueError("target script cannot be 'unknown'")
    if src in (tgt, UNKNOWN):
        return text
    if src == ARABIC:
        text = _normalize_arabic(text)

    if (src, tgt) in _DIRECT:
        return _DIRECT[(src, tgt)].convert(text)

    # Route via the Latin pivot.
    if (src, LATIN) in _DIRECT and (LATIN, tgt) in _DIRECT:
        latin = _DIRECT[(src, LATIN)].convert(text)
        return _DIRECT[(LATIN, tgt)].convert(latin)

    raise ValueError(f"no transliteration path from {src!r} to {tgt!r}")


def to_latin(text: str, source: ScriptCode | None = None) -> str:
    """Transliterate ``text`` to the modern Turkmen Latin alphabet."""
    return convert(text, source=source, target=LATIN)


def to_cyrillic(text: str, source: ScriptCode | None = None) -> str:
    """Transliterate ``text`` to the Turkmen Cyrillic alphabet."""
    return convert(text, source=source, target=CYRILLIC)


def to_arabic(text: str, source: ScriptCode | None = None) -> str:
    """
    Transliterate ``text`` to Perso-Arabic (EXPERIMENTAL).

    See :mod:`pyragy.tables` for caveats.
    """
    return convert(text, source=source, target=ARABIC)
