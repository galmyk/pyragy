"""pyragy — Turkmen writing-system conversion and fuzzy search.

Named after Magtymguly *Pyragy*, the 18th-century Turkmen poet.

Quick start::

    import pyragy

    pyragy.to_latin("Салам")        # -> "Salam"
    pyragy.to_cyrillic("Aşgabat")   # -> "Ашгабат"
    pyragy.to_arabic("salam")       # -> "سالام" (EXPERIMENTAL)
    pyragy.convert("Салам", target=pyragy.LATIN)  # -> "Salam"
    pyragy.detect_script("Салам")   # -> "cyrl"
    # cross-script fuzzy search
    pyragy.search("ashgabat", ["Aşgabat", "Mary"])
"""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

from ._engine import Transliterator
from .fuzzy import (
    Match,
    SearchIndex,
    best_match,
    damerau_levenshtein,
    folded_similarity,
    search,
    similarity,
)
from .normalize import fold
from .transliterate import (
    ARABIC,
    CYRILLIC,
    LATIN,
    UNKNOWN,
    ScriptCode,
    convert,
    detect_script,
    to_arabic,
    to_cyrillic,
    to_latin,
)

try:
    __version__ = version("pyragy")
except PackageNotFoundError:  # pragma: no cover - uninstalled source tree
    __version__ = "0.0.0+unknown"

__all__ = [
    "ARABIC",
    "CYRILLIC",
    "LATIN",
    "UNKNOWN",
    "Match",
    "ScriptCode",
    "SearchIndex",
    "Transliterator",
    "__version__",
    "best_match",
    "convert",
    "damerau_levenshtein",
    "detect_script",
    "fold",
    "folded_similarity",
    "search",
    "similarity",
    "to_arabic",
    "to_cyrillic",
    "to_latin",
]
