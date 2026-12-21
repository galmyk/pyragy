"""High-level transliteration API and script detection.

Public entry points::

    detect_script("Salam")             -> "latn"
    to_latin("Салам")                  -> "Salam"
    to_cyrillic("Salam")               -> "Салам"
    convert("Салам", target="latn")    -> "Salam"
    convert("Салам", source="cyrl", target="arab")  # via Latin
"""

from __future__ import annotations

from typing import Literal, cast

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
def _classify_char(ch: str) -> ScriptCode | None:
    code = ord(ch)
    if 0x0400 <= code <= 0x04FF or 0x0500 <= code <= 0x052F:
        return CYRILLIC
    if (
        0x0600 <= code <= 0x06FF
        or 0x0750 <= code <= 0x077F
        or 0x08A0 <= code <= 0x08FF
        or 0xFB50 <= code <= 0xFDFF
        or 0xFE70 <= code <= 0xFEFF
    ):
        return ARABIC
    if ch.isalpha():
        # Other alphabetic chars (incl. Turkmen Latin) -> Latin.
        return LATIN
    return None


def detect_script(text: str) -> ScriptCode:
    """Return the dominant script of ``text``.

    Returns one of ``latn``, ``cyrl``, ``arab``, or ``unknown``.
    """
    counts: dict[ScriptCode, int] = {LATIN: 0, CYRILLIC: 0, ARABIC: 0}
    for ch in text:
        kind = _classify_char(ch)
        if kind is not None:
            counts[kind] += 1
    if not any(counts.values()):
        return UNKNOWN
    return max(counts, key=lambda k: counts[k])


# --- Conversion -------------------------------------------------------
def convert(
    text: str, *, source: ScriptCode | None = None, target: ScriptCode = LATIN
) -> str:
    """Convert ``text`` from ``source`` script to ``target`` script.

    ``source`` is auto-detected when omitted.
    Pairs without a direct table are routed through
    Latin (e.g. Cyrillic -> Arabic = Cyrillic -> Latin -> Arabic).
    """
    src = cast(ScriptCode, (source or detect_script(text)).lower())
    tgt = cast(ScriptCode, target.lower())
    if src in (tgt, UNKNOWN):
        return text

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
